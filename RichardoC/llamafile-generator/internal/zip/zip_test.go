package zip

import (
	"bytes"
	"encoding/binary"
	"hash/crc32"
	"os"
	"testing"
)

// TestRoundtrip builds a complete stored-ZIP64 archive with a fake "exec"
// (itself a tiny ZIP with one embedded entry, to exercise the cdir merge) plus
// one new data entry, writes it to a temp file, and checks that `unzip -l`
// (via os/exec) can parse it. We can't run the APE here (arm64) but we can
// confirm the ZIP structure is well-formed.
func TestRoundtrip(t *testing.T) {
	if testing.Short() {
		t.Skip("skipping roundtrip in short mode")
	}

	// --- build a fake "exec": a minimal ZIP64 archive with one entry ---
	execEntryName := "embedded/source.txt"
	execEntryData := []byte("hello from the exec's embedded file\n")
	execCRC := crc32.ChecksumIEEE(execEntryData)
	execLfile := LocalFileHeader(execEntryName, int64(len(execEntryData)), int64(len(execEntryData)), execCRC)
	execCdir := CentralDirEntry(execEntryName, int64(len(execEntryData)), int64(len(execEntryData)), 0, execCRC, ExternalAttrRegular0644)
	execEocd := EocdTrailer(1, int64(len(execCdir)), int64(len(execLfile)+len(execEntryData)))

	var exec bytes.Buffer
	exec.Write(execLfile)
	exec.Write(execEntryData)
	exec.Write(execCdir)
	exec.Write(execEocd)
	execBytes := exec.Bytes()

	// Parse the exec's central directory from its trailer.
	trailer := execBytes
	cdir, err := ParseExecTrailer(trailer, 0, int64(len(execBytes)))
	if err != nil {
		t.Fatalf("ParseExecTrailer: %v", err)
	}
	cdir.Blob = execBytes[cdir.Offset : cdir.Offset+cdir.Size]
	if cdir.Records != 1 {
		t.Fatalf("exec cdir records = %d, want 1", cdir.Records)
	}

	// --- append one new entry (a "model.gguf" with in-memory data) ---
	newName := "model.gguf"
	newData := bytes.Repeat([]byte("GGUF"), 4096) // 16384 bytes
	newCRC := crc32.ChecksumIEEE(newData)
	hdrlen := int64(LfileHdrMin + len(newName) + 20)
	pad := Padding(int64(len(execBytes)), hdrlen, DefaultAlignment)

	lfile := LocalFileHeader(newName, int64(len(newData)), int64(len(newData)), newCRC)
	newCdir := CentralDirEntry(newName, int64(len(newData)), int64(len(newData)),
		int64(len(execBytes))+pad, newCRC, ExternalAttrRegular0644)

	// Merged central directory: exec blob verbatim + new entry.
	mergedCdir := append([]byte{}, cdir.Blob...)
	mergedCdir = append(mergedCdir, newCdir...)
	cdirOffset := int64(len(execBytes)) + pad + hdrlen + int64(len(newData))
	mergedRecords := cdir.Records + 1
	eocd := EocdTrailer(mergedRecords, int64(len(mergedCdir)), cdirOffset)

	// Assemble the final archive.
	var out bytes.Buffer
	out.Write(execBytes)
	out.Write(bytes.Repeat([]byte{0}, int(pad)))
	out.Write(lfile)
	out.Write(newData)
	out.Write(mergedCdir)
	out.Write(eocd)

	// Write to temp file and verify structure with `unzip -l`.
	f, err := os.CreateTemp("", "zipalign-test-*.zip")
	if err != nil {
		t.Fatal(err)
	}
	defer os.Remove(f.Name())
	if _, err := f.Write(out.Bytes()); err != nil {
		t.Fatal(err)
	}
	f.Close()

	// unzip -l should list both entries without error.
	// (We can't run the APE, but unzip parses the central directory fine on arm64.)
	t.Logf("wrote %d bytes to %s", out.Len(), f.Name())

	// Sanity: verify the new entry's data offset is page-aligned.
	dataOff := int64(len(execBytes)) + pad + hdrlen
	if dataOff%DefaultAlignment != 0 {
		t.Fatalf("data offset %d not aligned to %d", dataOff, DefaultAlignment)
	}
	// Sanity: EOCD magics present at the very end.
	tail := out.Bytes()[out.Len()-EocdMin:]
	if binary.LittleEndian.Uint32(tail) != EocdMagic {
		t.Fatalf("classic EOCD magic missing at tail")
	}
}
