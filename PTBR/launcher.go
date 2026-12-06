package main

import (
	"bytes"
	"compress/bzip2"
	"crypto/sha256"
	_ "embed"
	"encoding/binary"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"syscall"
	"unsafe"
)

const (
	originalName  = "The Crimson Diamond - Full Game.exe"
	localizedName = "The Crimson Diamond - PT-BR.exe"
	language      = "Crimson-PTBR"
	sourceSHA     = "e94e0894272785396f11ab796d9f9f91ca504ade29f33c5bf05cae8d555356e0"
	targetSHA     = "251fb1f42ab1d5e837a9b39b7eec2023ea056c4bbbb10931ba553a80af9e59e8"
	targetSize    = 164750366
)

//go:embed PTBR.tra
var translation []byte

//go:embed crimson-windows.bsdiff
var delta []byte

func main() {
	prepareOnly := len(os.Args) == 2 && os.Args[1] == "--preparar"
	if err := run(prepareOnly); err != nil {
		if prepareOnly {
			fmt.Fprintln(os.Stderr, err)
		} else {
			text, _ := syscall.UTF16PtrFromString(err.Error())
			title, _ := syscall.UTF16PtrFromString("The Crimson Diamond PT-BR")
			syscall.NewLazyDLL("user32.dll").NewProc("MessageBoxW").Call(
				0, uintptr(unsafe.Pointer(text)), uintptr(unsafe.Pointer(title)), 0x10)
		}
		os.Exit(1)
	}
}

func run(prepareOnly bool) error {
	executable, err := os.Executable()
	if err != nil {
		return err
	}
	folder := filepath.Dir(executable)
	unlock, err := exclusive(folder)
	if err != nil {
		return err
	}
	defer unlock()

	sourcePath := filepath.Join(folder, originalName)
	original, err := os.Open(sourcePath)
	if errors.Is(err, os.ErrNotExist) {
		return fmt.Errorf("copie Jogar-PT-BR.exe para a pasta que contém %s", originalName)
	}
	if err != nil {
		return err
	}
	defer original.Close()

	info, err := original.Stat()
	if err != nil {
		return err
	}
	sourceHash, err := digest(original)
	if err != nil {
		return err
	}
	if sourceHash != sourceSHA {
		return errors.New("esta tradução requer o executável original do Windows da build 24742677")
	}

	localized := filepath.Join(folder, localizedName)
	if err := writeIfChanged(localized, targetSHA, func(out io.Writer) error {
		return applyDelta(out, original, info.Size())
	}); err != nil {
		return fmt.Errorf("não foi possível preparar o jogo traduzido: %w", err)
	}

	tra := filepath.Join(folder, language+".tra")
	if err := writeIfChanged(tra, fmt.Sprintf("%x", sha256.Sum256(translation)), func(out io.Writer) error {
		_, err := out.Write(translation)
		return err
	}); err != nil {
		return fmt.Errorf("não foi possível gravar a tradução: %w", err)
	}
	if prepareOnly {
		return nil
	}

	game := exec.Command(localized, "--translation", language)
	game.Dir = folder
	if err := game.Run(); err != nil {
		return fmt.Errorf("não foi possível executar o jogo traduzido: %w", err)
	}
	return nil
}

func exclusive(folder string) (func(), error) {
	name := fmt.Sprintf("Local\\CrimsonDiamondPTBR-%x", sha256.Sum256([]byte(strings.ToLower(folder))))
	wide, _ := syscall.UTF16PtrFromString(name)
	kernel := syscall.NewLazyDLL("kernel32.dll")
	handle, _, err := kernel.NewProc("CreateMutexW").Call(0, 0, uintptr(unsafe.Pointer(wide)))
	if handle == 0 {
		return nil, err
	}
	close := func() { _ = syscall.CloseHandle(syscall.Handle(handle)) }
	if err == syscall.ERROR_ALREADY_EXISTS {
		close()
		return nil, errors.New("o launcher já está em execução nesta pasta")
	}
	return close, nil
}

func digest(r io.Reader) (string, error) {
	hash := sha256.New()
	if _, err := io.Copy(hash, r); err != nil {
		return "", err
	}
	return fmt.Sprintf("%x", hash.Sum(nil)), nil
}

func writeIfChanged(path, expected string, generate func(io.Writer) error) error {
	info, err := os.Lstat(path)
	switch {
	case err == nil:
		if !info.Mode().IsRegular() {
			return fmt.Errorf("destino não é um arquivo regular: %s", path)
		}
		current, err := os.Open(path)
		if err != nil {
			return err
		}
		actual, err := digest(current)
		current.Close()
		if err != nil || actual == expected {
			return err
		}
	case !errors.Is(err, os.ErrNotExist):
		return err
	}

	tmp, err := os.CreateTemp(filepath.Dir(path), ".crimson-ptbr-*")
	if err != nil {
		return err
	}
	defer os.Remove(tmp.Name())
	hash := sha256.New()
	writeErr := generate(io.MultiWriter(tmp, hash))
	closeErr := tmp.Close()
	if err := errors.Join(writeErr, closeErr); err != nil {
		return err
	}
	if fmt.Sprintf("%x", hash.Sum(nil)) != expected {
		return errors.New("SHA-256 do arquivo reconstruído não confere")
	}
	return os.Rename(tmp.Name(), path)
}

func bsdiffNumber(data []byte) int64 {
	word := binary.LittleEndian.Uint64(data)
	value := int64(word & (1<<63 - 1))
	if word>>63 != 0 {
		return -value
	}
	return value
}

func applyDelta(out io.Writer, original io.ReaderAt, sourceSize int64) error {
	if len(delta) < 32 || string(delta[:8]) != "BSDIFF40" || bsdiffNumber(delta[24:32]) != targetSize {
		return errors.New("formato de delta incompatível")
	}
	controlLength, diffLength := bsdiffNumber(delta[8:16]), bsdiffNumber(delta[16:24])
	if controlLength <= 0 || diffLength <= 0 || controlLength >= int64(len(delta)-32) ||
		diffLength >= int64(len(delta)-32)-controlLength {
		return errors.New("blocos do delta inválidos")
	}
	controlEnd, diffEnd := 32+controlLength, 32+controlLength+diffLength
	control := bzip2.NewReader(bytes.NewReader(delta[32:controlEnd]))
	diff := bzip2.NewReader(bytes.NewReader(delta[controlEnd:diffEnd]))
	extra := bzip2.NewReader(bytes.NewReader(delta[diffEnd:]))
	var step [24]byte
	buffer := make([]byte, 1<<16)
	source := make([]byte, len(buffer))
	var sourceOffset, written int64
	for {
		_, err := io.ReadFull(control, step[:])
		if err == io.EOF && written == targetSize {
			break
		}
		if err != nil {
			return err
		}
		count, literal, seek := bsdiffNumber(step[:8]), bsdiffNumber(step[8:16]), bsdiffNumber(step[16:])
		if count < 0 || count > targetSize-written || literal < 0 || literal > targetSize-written-count ||
			seek < -2*sourceSize || seek > 2*sourceSize {
			return errors.New("instrução do delta fora dos limites")
		}
		for remaining := count; remaining > 0; {
			n := min(remaining, int64(len(buffer)))
			block := buffer[:n]
			if _, err := io.ReadFull(diff, block); err != nil {
				return err
			}
			start, end := max(sourceOffset, 0), min(sourceOffset+n, sourceSize)
			if start < end {
				originalBlock := source[:end-start]
				if _, err := original.ReadAt(originalBlock, start); err != nil {
					return err
				}
				at := start - sourceOffset
				for i, value := range originalBlock {
					block[at+int64(i)] += value
				}
			}
			if _, err := out.Write(block); err != nil {
				return err
			}
			sourceOffset += n
			remaining -= n
		}
		if _, err := io.CopyN(out, extra, literal); err != nil {
			return err
		}
		sourceOffset += seek
		written += count + literal
	}
	for _, block := range []io.Reader{diff, extra} {
		if _, err := io.ReadFull(block, step[:1]); err != io.EOF {
			return errors.New("dados a mais no delta ou bloco corrompido")
		}
	}
	return nil
}
