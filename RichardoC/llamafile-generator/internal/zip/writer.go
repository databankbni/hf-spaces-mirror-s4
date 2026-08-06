package zip

import "fmt"

// uint32Sentinel is the ZIP64 "real value is in the extra field" marker.
const uint32Sentinel = 0xffffffff

// LocalFileHeader builds the local file header for a stored (uncompressed)
// ZIP64 entry, exactly as zipalign emits it:
//
//	[30 bytes fixed][name][ZIP64 extra: id=1, size=16, usize=8, csize=8]
//
// The 30-byte compressed/uncompressed size fields are the 0xffffffff
// sentinel; the real sizes live in the ZIP64 extra. Total length =
// 30 + len(name) + 20.
//
// The CRC field may be 0 for single-pass streaming: the llamafile/cosmopolitan
// loader never validates CRC (it reads sizes from the ZIP64 extra and finds
// data via the name/extra lengths), and standard ZIP tools validate against
// the central directory's CRC (written separately by CentralDirEntry). The
// real CRC is stored in the central directory entry, which is emitted at the
// end of the archive after all data has been streamed.
//
// If streaming is true, sets the data descriptor flag (bit 3) so that ZIP
// readers like Info-ZIP unzip know to take the CRC from the data descriptor /
// central directory rather than the local header. Use DataDescriptor() to emit
// the 24-byte descriptor after the data.
func LocalFileHeader(name string, size, compSize int64, crc uint32) []byte {
	return localFileHeader(name, size, compSize, crc, 0)
}

// LocalFileHeaderStreaming is like LocalFileHeader but sets the data
// descriptor flag (bit 3) and writes CRC=0. The real CRC is emitted in a
// DataDescriptor after the data and in the CentralDirEntry.
func LocalFileHeaderStreaming(name string, size, compSize int64) []byte {
	return localFileHeader(name, size, compSize, 0, GflagDataDescriptor)
}

func localFileHeader(name string, size, compSize int64, crc uint32, flags uint16) []byte {
	flags |= GflagUtf8
	namlen := len(name)
	extlen := 2 + 2 + 8 + 8 // 20
	hdrlen := LfileHdrMin + namlen + extlen
	buf := make([]byte, hdrlen)
	p := 0
	put32(buf[p:], LfileMagic)
	p += 4
	put16(buf[p:], Era2001) // version needed
	p += 2
	put16(buf[p:], flags) // general purpose flag (utf8 + maybe data descriptor)
	p += 2
	put16(buf[p:], CompressionNone) // compression method
	p += 2
	put16(buf[p:], DosTime) // last mod time
	p += 2
	put16(buf[p:], DosDate) // last mod date
	p += 2
	put32(buf[p:], crc) // crc32
	p += 4
	put32(buf[p:], uint32Sentinel) // compressed size (sentinel)
	p += 4
	put32(buf[p:], uint32Sentinel) // uncompressed size (sentinel)
	p += 4
	put16(buf[p:], uint16(namlen)) // filename length
	p += 2
	put16(buf[p:], uint16(extlen)) // extra field length
	p += 2
	copy(buf[p:], name) // filename
	p += namlen
	// ZIP64 extra: header id, data size, uncompressed size, compressed size.
	put16(buf[p:], ExtraZip64)
	p += 2
	put16(buf[p:], 16) // 8 + 8
	p += 2
	put64(buf[p:], uint64(size)) // uncompressed size
	p += 8
	put64(buf[p:], uint64(compSize)) // compressed size
	p += 8
	if p != hdrlen {
		panic(fmt.Sprintf("zip: local header length mismatch: %d != %d", p, hdrlen))
	}
	return buf
}

// CentralDirEntry builds a central-directory file header for a stored ZIP64
// entry, exactly as zipalign emits it:
//
//	[46 bytes fixed][name][ZIP64 extra: id=1, size=24, usize=8, csize=8, offset=8]
//
// The 46-byte compressed/uncompressed size and lfile-offset fields are the
// 0xffffffff sentinel; real values live in the ZIP64 extra. Total length =
// 46 + len(name) + 28.
func CentralDirEntry(name string, size, compSize, lfileOffset int64, crc uint32, externalAttr uint32) []byte {
	namlen := len(name)
	extlen := 2 + 2 + 8 + 8 + 8 // 28
	hdrlen := CfileHdrMin + namlen + extlen
	buf := make([]byte, hdrlen)
	p := 0
	put32(buf[p:], CfileMagic)
	p += 4
	put16(buf[p:], uint16(OsUnix<<8|Era2001)) // version made by
	p += 2
	put16(buf[p:], Era2001) // version needed
	p += 2
	put16(buf[p:], GflagUtf8) // general purpose flag
	p += 2
	put16(buf[p:], CompressionNone) // compression method
	p += 2
	put16(buf[p:], DosTime) // last mod time
	p += 2
	put16(buf[p:], DosDate) // last mod date
	p += 2
	put32(buf[p:], crc) // crc32
	p += 4
	put32(buf[p:], uint32Sentinel) // compressed size (sentinel)
	p += 4
	put32(buf[p:], uint32Sentinel) // uncompressed size (sentinel)
	p += 4
	put16(buf[p:], uint16(namlen)) // filename length
	p += 2
	put16(buf[p:], uint16(extlen)) // extra field length
	p += 2
	put16(buf[p:], 0) // comment length
	p += 2
	put16(buf[p:], 0) // disk number start
	p += 2
	put16(buf[p:], IattrBinary) // internal attributes
	p += 2
	put32(buf[p:], externalAttr) // external attributes
	p += 4
	put32(buf[p:], uint32Sentinel) // lfile offset (sentinel)
	p += 4
	copy(buf[p:], name) // filename
	p += namlen
	// ZIP64 extra: header id, data size, uncompressed, compressed, lfile offset.
	put16(buf[p:], ExtraZip64)
	p += 2
	put16(buf[p:], 24) // 8 + 8 + 8
	p += 2
	put64(buf[p:], uint64(size)) // uncompressed size
	p += 8
	put64(buf[p:], uint64(compSize)) // compressed size
	p += 8
	put64(buf[p:], uint64(lfileOffset)) // lfile offset
	p += 8
	if p != hdrlen {
		panic(fmt.Sprintf("zip: central dir entry length mismatch: %d != %d", p, hdrlen))
	}
	return buf
}

// EocdTrailer builds the ZIP64 end-of-central-directory record, the ZIP64
// EOCD locator, and the classic EOCD record (98 bytes total), exactly as
// zipalign emits them. cdirOffset/cdirSize describe the *merged* central
// directory (exec entries + new entries); records is the merged entry count.
func EocdTrailer(records int64, cdirSize, cdirOffset int64) []byte {
	buf := make([]byte, 0, Eocd64Min+Eocd64LocatorSize+EocdMin)

	// ZIP64 EOCD (56 bytes).
	e64 := make([]byte, Eocd64Min)
	p := 0
	put32(e64[p:], Eocd64Magic)
	p += 4
	put64(e64[p:], uint64(Eocd64Min-12)) // size of EOCD64 record (excl. magic + this field)
	p += 8
	put16(e64[p:], uint16(OsUnix<<8|Era2001)) // version made by
	p += 2
	put16(e64[p:], Era2001) // version needed
	p += 2
	put32(e64[p:], 0) // number of this disk
	p += 4
	put32(e64[p:], 0) // number of disk with start of central directory
	p += 4
	put64(e64[p:], uint64(records)) // number of records on disk
	p += 8
	put64(e64[p:], uint64(records)) // number of records
	p += 8
	put64(e64[p:], uint64(cdirSize)) // size of central directory
	p += 8
	put64(e64[p:], uint64(cdirOffset)) // offset of central directory
	p += 8
	buf = append(buf, e64...)

	// ZIP64 EOCD locator (20 bytes).
	loc := make([]byte, Eocd64LocatorSize)
	p = 0
	put32(loc[p:], Eocd64LocatorMagic)
	p += 4
	put32(loc[p:], 0) // disk with EOCD64
	p += 4
	put64(loc[p:], uint64(cdirOffset+cdirSize)) // offset of EOCD64
	p += 8
	put32(loc[p:], 1) // total number of disks
	p += 4
	buf = append(buf, loc...)

	// Classic EOCD (22 bytes).
	e := make([]byte, EocdMin)
	p = 0
	put32(e[p:], EocdMagic)
	p += 4
	put16(e[p:], 0) // number of this disk
	p += 2
	put16(e[p:], 0) // number of disk with start of central directory
	p += 2
	put16(e[p:], uint16(records)) // number of records on disk
	p += 2
	put16(e[p:], uint16(records)) // number of records
	p += 2
	put32(e[p:], uint32(cdirSize)) // size of central directory
	p += 4
	put32(e[p:], uint32Sentinel) // offset of central directory (sentinel)
	p += 4
	put16(e[p:], 0) // comment length
	p += 2
	buf = append(buf, e...)

	return buf
}

// Padding returns the number of zero bytes to emit at the current output
// offset `cur` so that the data payload (which starts at cur + pad + hdrlen)
// lands on an alignment boundary. This matches zipalign's:
//
//	while ((zsize + hdrlen) & (align - 1)) ++zsize;
func Padding(cur, hdrlen, align int64) int64 {
	if align <= 0 {
		return 0
	}
	off := cur + hdrlen
	r := off % align
	if r == 0 {
		return 0
	}
	return align - r
}

// DataDescriptorSize is the byte length of a ZIP64 data descriptor record
// (with the recommended signature): 4 (sig) + 4 (CRC) + 8 (comp) + 8 (uncomp)
// = 24.
const DataDescriptorSize = 24

// DataDescriptor builds a ZIP64 data descriptor record, emitted after the
// stored data when the local file header has the data descriptor flag (bit 3)
// set. The signature (0x08074b50) is included for maximum compatibility —
// some readers require it to locate the descriptor.
//
// Layout: [sig 4B][CRC-32 4B][compressed size 8B][uncompressed size 8B].
func DataDescriptor(crc uint32, compSize, uncompSize int64) []byte {
	buf := make([]byte, DataDescriptorSize)
	p := 0
	put32(buf[p:], DataDescriptorMagic) // optional but recommended signature
	p += 4
	put32(buf[p:], crc) // CRC-32
	p += 4
	put64(buf[p:], uint64(compSize)) // compressed size (ZIP64: 8 bytes)
	p += 8
	put64(buf[p:], uint64(uncompSize)) // uncompressed size (ZIP64: 8 bytes)
	p += 8
	return buf
}
