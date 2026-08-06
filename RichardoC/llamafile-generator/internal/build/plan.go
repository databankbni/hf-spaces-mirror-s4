package build

import (
	"fmt"

	"llamafile-generator/internal/hf"
	zipzip "llamafile-generator/internal/zip"
)

// Entry is one file appended after the APE exec: either a GGUF streamed from
// Hugging Face or the in-memory .args.
type Entry struct {
	Name     string // ZIP entry name (basename)
	Size     int64  // uncompressed == compressed (stored)
	IsArgs   bool
	File     *hf.File // for GGUF entries (nil for .args)
	LfileOff int64    // absolute offset of the local file header
	DataOff  int64    // absolute offset of the data payload (page-aligned)
	Pad      int64    // zero bytes emitted before the local file header
	HdrLen   int64    // local file header length (30 + namlen + 20)
	CdirLen  int64    // central dir entry length (46 + namlen + 28)
	DescLen  int64    // data descriptor length (24 for streamed GGUFs, 0 for .args)
}

// Plan is the fully computed, deterministic layout of the output llamafile.
// Every offset and the total size are known up front from the APE exec size,
// the exec's central directory, the GGUF sizes (from the HF API), and the
// .args bytes — before any byte is streamed.
type Plan struct {
	ExecSize    int64
	ExecCdir    zipzip.ExecCentralDir
	Entries     []*Entry
	CdirOffset  int64 // merged central directory offset
	CdirSize    int64 // exec cdir + new entries
	TotalSize   int64 // full output size (for Content-Length)
	Args        []byte
	Shape       hf.Shape
	Version     string // resolved tag
	Filename    string // suggested .llamafile download name
	Alignment   int64
}

// PlanInput gathers everything Plan needs.
type PlanInput struct {
	Exec       zipzip.ExecCentralDir // from llamafile.Cache
	ExecSize   int64
	Shape      hf.Shape
	Args       []byte
	Version    string
	Alignment  int64 // 0 → zip.DefaultAlignment
}

// Filename derives the .llamafile download filename from the shape.
func Filename(shape hf.Shape) string {
	return shape.FilenameBase() + ".llamafile"
}

// PlanLayout computes all offsets and the total size.
func PlanLayout(in PlanInput) Plan {
	align := in.Alignment
	if align <= 0 {
		align = zipzip.DefaultAlignment
	}

	// Build the entry list in output order: main (or shards) first, then
	// mmproj, then .args last.
	var entries []*Entry
	addFile := func(f *hf.File) {
		name := f.Name
		entries = append(entries, &Entry{
			Name:    name,
			Size:    f.Size,
			File:    f,
			HdrLen:  int64(zipzip.LfileHdrMin) + int64(len(name)) + 20,
			CdirLen: int64(zipzip.CfileHdrMin) + int64(len(name)) + 28,
		})
	}
	for _, f := range in.Shape.All {
		if f == in.Shape.Mmproj {
			continue // mmproj added after the main/shards
		}
		addFile(f)
	}
	if in.Shape.Mmproj != nil {
		addFile(in.Shape.Mmproj)
	}
	// .args entry (always last, no data descriptor — CRC is known upfront).
	entries = append(entries, &Entry{
		Name:    ".args",
		Size:    int64(len(in.Args)),
		IsArgs:  true,
		HdrLen:  int64(zipzip.LfileHdrMin) + int64(len(".args")) + 20,
		CdirLen: int64(zipzip.CfileHdrMin) + int64(len(".args")) + 28,
		DescLen: 0,
	})
	// GGUF entries get a 24-byte data descriptor (CRC computed on the fly).
	for _, e := range entries {
		if !e.IsArgs {
			e.DescLen = zipzip.DataDescriptorSize
		}
	}

	// Walk forward assigning offsets.
	cur := in.ExecSize
	for _, e := range entries {
		pad := zipzip.Padding(cur, e.HdrLen, align)
		e.Pad = pad
		e.LfileOff = cur + pad
		e.DataOff = e.LfileOff + e.HdrLen
		cur = e.DataOff + e.Size + e.DescLen
	}

	cdirOffset := cur
	newCdirSize := int64(0)
	for _, e := range entries {
		newCdirSize += e.CdirLen
	}
	cdirSize := in.Exec.Size + newCdirSize
	total := cdirOffset + cdirSize + int64(zipzip.Eocd64Min+zipzip.Eocd64LocatorSize+zipzip.EocdMin)

	return Plan{
		ExecSize:   in.ExecSize,
		ExecCdir:   in.Exec,
		Entries:    entries,
		CdirOffset: cdirOffset,
		CdirSize:   cdirSize,
		TotalSize:  total,
		Args:       in.Args,
		Shape:      in.Shape,
		Version:    in.Version,
		Filename:   Filename(in.Shape),
		Alignment:  align,
	}
}

// String returns a short human-readable summary (for logs / validate JSON).
func (p Plan) String() string {
	return fmt.Sprintf("plan: exec=%dB, %d new entries, cdir@%d (%dB), total=%dB (%.2f GiB)",
		p.ExecSize, len(p.Entries), p.CdirOffset, p.CdirSize, p.TotalSize, float64(p.TotalSize)/(1<<30))
}
