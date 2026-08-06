package zip

import "errors"

// ErrEocdNotFound is returned when no ZIP64 end-of-central-directory can be
// located in the provided trailer bytes.
var ErrEocdNotFound = errors.New("zip: ZIP64 end-of-central-directory not found in trailer")

// ExecCentralDir describes the APE executable's existing central directory,
// which must be merged into the final output verbatim (its entries' local
// file offsets point into the unchanged exec bytes).
type ExecCentralDir struct {
	Size    int64  // byte length of the central directory blob
	Offset  int64  // absolute offset of the blob within the exec
	Records int64  // number of central-directory entries in the blob
	Blob    []byte // the raw central-directory bytes [Offset, Offset+Size)
}

// ParseExecTrailer locates the ZIP64 end-of-central-directory in the last
// <=64KB of an APE executable and returns its central-directory metadata.
//
//	trailer     = exec[size-len(trailer) : size]
//	trailerBase = size - len(trailer)
//
// It mirrors zipalign's backward scan: first look for the ZIP64 EOCD locator
// (PK\6\7), validate the ZIP64 EOCD (PK\6\6) it points at, and read the
// central-directory offset/size/record-count from it. A classic-EOCD
// (PK\5\6) fallback is included for non-ZIP64 inputs.
func ParseExecTrailer(trailer []byte, trailerBase, size int64) (ExecCentralDir, error) {
	// Search backwards for the ZIP64 EOCD locator.
	for i := len(trailer) - Eocd64LocatorSize; i >= 0; i-- {
		if le32(trailer[i:]) != Eocd64LocatorMagic {
			continue
		}
		eocd64Offset := int64(le64(trailer[i+8:]))
		if eocd64Offset < trailerBase || eocd64Offset+Eocd64Min > size {
			continue
		}
		rel := eocd64Offset - trailerBase
		if rel+int64(Eocd64Min) > int64(len(trailer)) {
			// The EOCD64 record isn't fully contained in the trailer slice we
			// were given; the caller must fetch a wider window.
			return ExecCentralDir{}, ErrEocdNotFound
		}
		rec := trailer[rel : rel+Eocd64Min]
		if le32(rec) != Eocd64Magic {
			continue
		}
		recordsOnDisk := int64(le64(rec[24:]))
		records := int64(le64(rec[32:]))
		cdirSize := int64(le64(rec[40:]))
		cdirOffset := int64(le64(rec[48:]))
		if recordsOnDisk != records || records == 0 {
			continue
		}
		if cdirOffset < 0 || cdirOffset+cdirSize > size {
			continue
		}
		return ExecCentralDir{
			Size:    cdirSize,
			Offset:  cdirOffset,
			Records: records,
			// Blob is filled by the caller from a Range fetch of [Offset, Offset+Size].
		}, nil
	}

	// Fallback: classic EOCD (non-ZIP64). The llamafile exec is ZIP64, so this
	// path is mostly defensive.
	for i := len(trailer) - EocdMin; i >= 0; i-- {
		if le32(trailer[i:]) != EocdMagic {
			continue
		}
		recordsOnDisk := int(le16(trailer[i+8:]))
		records := int(le16(trailer[i+10:]))
		if recordsOnDisk != records || records == 0 {
			continue
		}
		cdirSize := int64(le32(trailer[i+12:]))
		cdirOffset := int64(le32(trailer[i+16:]))
		if cdirOffset == 0xffffffff || cdirOffset < 0 || cdirOffset+cdirSize > size {
			continue
		}
		return ExecCentralDir{
			Size:    cdirSize,
			Offset:  cdirOffset,
			Records: int64(records),
		}, nil
	}
	return ExecCentralDir{}, ErrEocdNotFound
}

// --- little-endian readers (no bounds checks beyond what the call site guarantees) ---

func le16(b []byte) uint16 { return uint16(b[0]) | uint16(b[1])<<8 }

func le32(b []byte) uint32 {
	return uint32(b[0]) | uint32(b[1])<<8 | uint32(b[2])<<16 | uint32(b[3])<<24
}

func le64(b []byte) uint64 {
	return uint64(b[0]) | uint64(b[1])<<8 | uint64(b[2])<<16 | uint64(b[3])<<24 |
		uint64(b[4])<<32 | uint64(b[5])<<40 | uint64(b[6])<<48 | uint64(b[7])<<56
}

// --- little-endian writers ---

func put16(b []byte, v uint16) { b[0] = byte(v); b[1] = byte(v >> 8) }

func put32(b []byte, v uint32) {
	b[0] = byte(v)
	b[1] = byte(v >> 8)
	b[2] = byte(v >> 16)
	b[3] = byte(v >> 24)
}

func put64(b []byte, v uint64) {
	b[0] = byte(v)
	b[1] = byte(v >> 8)
	b[2] = byte(v >> 16)
	b[3] = byte(v >> 24)
	b[4] = byte(v >> 32)
	b[5] = byte(v >> 40)
	b[6] = byte(v >> 48)
	b[7] = byte(v >> 56)
}
