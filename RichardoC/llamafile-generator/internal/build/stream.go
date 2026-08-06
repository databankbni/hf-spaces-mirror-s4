package build

import (
	"context"
	"fmt"
	"hash/crc32"
	"io"
	"net/http"

	"llamafile-generator/internal/hf"
	zipzip "llamafile-generator/internal/zip"
)

// Streamer emits the planned llamafile to w. It never buffers the whole
// archive; it streams the APE exec from GitHub, the GGUFs from Hugging Face
// (single pass, CRC computed on the fly), and the in-memory .args.
//
// The CRC32 for each entry is computed during the single data pass and stored
// for the central directory, which is written at the end. The local file
// header's CRC field is set to 0 as a placeholder. This works because:
//   - The llamafile/cosmopolitan ZIP loader never validates CRC (confirmed by
//     source: no CRC references in any zipos/*.c file). It reads file sizes
//     from the local header's ZIP64 extra and data via the local header's
//     name/extra lengths — CRC is irrelevant to it.
//   - Standard ZIP tools (unzip -t, Python zipfile.testzip()) validate CRC
//     against the CENTRAL DIRECTORY entry, not the local file header. So the
//     correct CRC in the central directory is what matters for compatibility.
//
// This halves the upstream bandwidth vs the two-pass approach (one HF download
// per GGUF instead of two).
type Streamer struct {
	Fetcher *hf.Fetcher
	// OpenExecBody returns a stream over the full APE executable body and its
	// exact size (from llamafile.Cache.OpenBody).
	OpenExecBody func(ctx context.Context, tag string) (io.ReadCloser, int64, error)
	Owner        string
	Repo         string
}

// Stream writes the entire llamafile to w. On error the response is likely
// partially written; callers should not attempt to send a different status.
func (s *Streamer) Stream(ctx context.Context, w io.Writer, plan *Plan) error {
	// Wrap w in a periodic flusher so the browser's download progress bar
	// moves during the large GGUF copy (not just between entries).
	fw := newFlushingWriter(w)

	// 1. APE executable body.
	body, bodySize, err := s.OpenExecBody(ctx, plan.Version)
	if err != nil {
		return err
	}
	n, err := io.CopyBuffer(fw, body, make([]byte, 1<<20))
	body.Close()
	if err != nil {
		return fmt.Errorf("exec body: %w", err)
	}
	if n != bodySize || n != plan.ExecSize {
		return fmt.Errorf("exec body short/long copy: %d != %d", n, plan.ExecSize)
	}

	// 2. New entries (GGUFs + .args), single pass. CRCs are computed during
	// the data stream and stored for the central directory (written in step 3).
	crcs := make([]uint32, len(plan.Entries))
	for i, e := range plan.Entries {
		if e.Pad > 0 {
			if _, err := fw.writeZero(e.Pad); err != nil {
				return fmt.Errorf("padding: %w", err)
			}
		}

		if e.IsArgs {
			// .args is in memory — compute CRC before writing the header.
			crc := crc32.ChecksumIEEE(plan.Args)
			crcs[i] = crc
			hdr := zipzip.LocalFileHeader(e.Name, e.Size, e.Size, crc)
			if _, err := fw.Write(hdr); err != nil {
				return fmt.Errorf(".args header: %w", err)
			}
			if _, err := fw.Write(plan.Args); err != nil {
				return fmt.Errorf(".args data: %w", err)
			}
			continue
		}

		// GGUF: single pass. Write the local header with bit 3 (data
		// descriptor) set and CRC=0, then stream the data through a tee that
		// computes CRC on the fly, then emit the data descriptor with the
		// real CRC.
		hdr := zipzip.LocalFileHeaderStreaming(e.Name, e.Size, e.Size)
		if _, err := fw.Write(hdr); err != nil {
			return fmt.Errorf("header %s: %w", e.Name, err)
		}

		h := crc32.NewIEEE()
		tee := io.MultiWriter(fw, h)
		url := e.File.ResolveURL(s.Owner, s.Repo)
		if err := s.Fetcher.CopyTo(ctx, url, e.Size, tee); err != nil {
			return fmt.Errorf("data %s: %w", e.Name, err)
		}
		crc := h.Sum32()
		crcs[i] = crc
		dd := zipzip.DataDescriptor(crc, e.Size, e.Size)
		if _, err := fw.Write(dd); err != nil {
			return fmt.Errorf("data descriptor %s: %w", e.Name, err)
		}
	}

	// 3. Merged central directory: exec entries verbatim, then new entries
	//    with the CRCs computed during the single data pass.
	if _, err := fw.Write(plan.ExecCdir.Blob); err != nil {
		return fmt.Errorf("exec cdir: %w", err)
	}
	for i, e := range plan.Entries {
		ce := zipzip.CentralDirEntry(e.Name, e.Size, e.Size, e.LfileOff, crcs[i], zipzip.ExternalAttrRegular0644)
		if _, err := fw.Write(ce); err != nil {
			return fmt.Errorf("cdir entry %s: %w", e.Name, err)
		}
	}

	// 4. EOCD trailer (ZIP64 EOCD + locator + classic EOCD).
	records := plan.ExecCdir.Records + int64(len(plan.Entries))
	trailer := zipzip.EocdTrailer(records, plan.CdirSize, plan.CdirOffset)
	if _, err := fw.Write(trailer); err != nil {
		return fmt.Errorf("eocd: %w", err)
	}
	fw.flush()
	return nil
}

// --- flushing writer ---

// flushingWriter writes to an underlying writer and, if it implements
// http.Flusher, flushes every flushEvery bytes so downstream buffers drain and
// the browser's download progress updates smoothly.
type flushingWriter struct {
	w          io.Writer
	f          http.Flusher
	n          int64
	flushEvery int64
}

func newFlushingWriter(w io.Writer) *flushingWriter {
	fw := &flushingWriter{w: w, flushEvery: 1 << 18} // 256 KiB
	if f, ok := w.(http.Flusher); ok {
		fw.f = f
	}
	return fw
}

func (fw *flushingWriter) Write(p []byte) (int, error) {
	n, err := fw.w.Write(p)
	fw.n += int64(n)
	if fw.f != nil && fw.n >= fw.flushEvery {
		fw.f.Flush()
		fw.n = 0
	}
	return n, err
}

func (fw *flushingWriter) writeZero(n int64) (int64, error) {
	const chunk = 1 << 16
	buf := make([]byte, chunk)
	var written int64
	for written < n {
		end := written + int64(len(buf))
		if end > n {
			end = n
		}
		nn, err := fw.Write(buf[:end-written])
		written += int64(nn)
		if err != nil {
			return written, err
		}
	}
	return written, nil
}

func (fw *flushingWriter) flush() {
	if fw.f != nil {
		fw.f.Flush()
	}
}
