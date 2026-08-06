// Package zip implements the subset of the ZIP64 format used by llamafile /
// zipalign: page-aligned, uncompressed (stored) entries, ZIP64 extras in every
// local header and central-directory entry, and a ZIP64 EOCD + locator +
// classic EOCD trailer.
//
// All constants and the byte layout mirror jart/zipalign's zip.h and
// zipalign.c so that the streamed output is byte-equivalent to what
// `zipalign -j0` would produce on disk (modulo the APE exec's own central
// directory, which is merged in verbatim).
package zip

// ZIP record magics (little-endian on disk; stored here as host ints).
const (
	LfileMagic = 0x04034b50 // PK\3\4  local file header
	CfileMagic = 0x02014b50 // PK\1\2  central directory file header
	EocdMagic  = 0x06054b50 // PK\5\6  end of central directory
	Eocd64Magic       = 0x06064b50 // PK\6\6  ZIP64 end of central directory
	Eocd64LocatorMagic = 0x07064b50 // PK\6\7  ZIP64 EOCD locator
)

// Eras / OS / flags.
const (
	Era2001            = 45 // PKZIP 4.5 (ZIP64)
	OsUnix             = 3
	GflagUtf8          = 0x800
	GflagDataDescriptor = 0x0008 // bit 3: CRC/sizes follow data in a data descriptor
	CompressionNone    = 0
)

// Extra field IDs.
const (
	ExtraZip64 = 0x0001
)

// DataDescriptorMagic is the optional (but recommended) signature that
// precedes a data descriptor record. Many readers require it to locate the
// descriptor after the stored data.
const DataDescriptorMagic = 0x08074b50

// Header sizes (bytes).
const (
	LfileHdrMin = 30
	CfileHdrMin = 46
	EocdMin        = 22
	Eocd64Min      = 56
	Eocd64LocatorSize = 20
)

// DefaultAlignment is zipalign's default two-power alignment: 65536 bytes.
// Padding is emitted *before* each local file header so the data payload
// lands on a page boundary (required for GPU mmap of the GGUF).
const DefaultAlignment = 65536

// DefaultTimestamp is zipalign's deterministic timestamp (2023-11-14
// 22:13:20 UTC). We derive the DOS time/date from it in UTC so the output is
// reproducible regardless of the container's timezone.
const DefaultTimestamp = 1700000000

// DosTime and DosDate are the DOS-encoded fields for DefaultTimestamp in UTC.
//
//	2023-11-14 22:13:20 UTC
//	date = ((year-1980)<<9) | (month<<5) | day   = 0x576E
//	time = (hour<<11) | (minute<<5) | (second/2) = 0xB1AA
const (
	DosDate = 0x576E
	DosTime = 0xB1AA
)

// ExternalAttrRegular0644 is the external file attributes for a regular,
// non-executable file with mode 0644, matching zipalign's NormalizeMode()
// output for such a file: (0100644) << 16.
const ExternalAttrRegular0644 = 0x81A40000

// IattrBinary is the internal attributes field (bit 0 clear = binary).
const IattrBinary = 0
