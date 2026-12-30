// OpenUltron per-user Windows bootstrapper. No shell or elevation needed.
package main

import (
	"archive/zip"
	"bytes"
	_ "embed"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
)

//go:embed payload.zip
var payload []byte

// Only extract into a new directory. Never overwrite an existing install.
func extract(dir string) error {
	z, err := zip.NewReader(bytes.NewReader(payload), int64(len(payload)))
	if err != nil {
		return err
	}
	if err := os.Mkdir(dir, 0700); err != nil {
		return err
	}
	for _, item := range z.File {
		if !filepath.IsLocal(item.Name) || !item.Mode().IsRegular() {
			return fmt.Errorf("invalid archive path %q", item.Name)
		}
		path := filepath.Join(dir, item.Name)
		if err := os.MkdirAll(filepath.Dir(path), 0700); err != nil {
			return err
		}
		if err := writeFile(path, item); err != nil {
			return err
		}
	}
	return nil
}

func writeFile(path string, item *zip.File) error {
	in, err := item.Open()
	if err != nil {
		return err
	}
	defer in.Close()
	out, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	if err != nil {
		return err
	}
	_, copyErr := io.Copy(out, in)
	err = out.Close()
	if copyErr != nil {
		return copyErr
	}
	return err
}

func run(dir, bin string, args ...string) error {
	cmd := exec.Command(filepath.Join(dir, bin), args...)
	cmd.Dir = dir
	cmd.Stdin, cmd.Stdout, cmd.Stderr = os.Stdin, os.Stdout, os.Stderr
	cmd.Env = append(os.Environ(), "UV_PROJECT_ENVIRONMENT="+filepath.Join(dir, ".venv"), "PYTHONNOUSERSITE=1")
	return cmd.Run()
}

func setup() error {
	if len(os.Args) == 3 && os.Args[1] == "--extract" {
		return extract(os.Args[2])
	}
	guest := len(os.Args) == 2 && os.Args[1] == "--guest"
	if len(os.Args) != 1 && !guest {
		return fmt.Errorf("usage: OpenUltron-x64.exe [--extract NEW_FOLDER]")
	}
	if runtime.GOOS != "windows" {
		return fmt.Errorf("Windows required")
	}
	base, err := os.UserCacheDir()
	if err != nil {
		return err
	}
	root := filepath.Join(base, "OpenUltron")
	if err = os.MkdirAll(root, 0700); err != nil {
		return err
	}
	version, err := os.MkdirTemp(root, "build-")
	if err != nil {
		return err
	}
	dir := filepath.Join(version, "app")
	fmt.Println("OpenUltron for Windows | Installing in", dir)
	if err = extract(dir); err != nil {
		return err
	}
	if guest {
		if err = os.WriteFile(filepath.Join(dir, ".guest"), []byte("1"), 0600); err != nil {
			return err
		}
	} else {
		// The only host folder mapped into Windows Sandbox contains this public
		// installer. Keep the virtual environment and settings outside the mapping.
		src, err := os.Executable()
		if err != nil {
			return err
		}
		installer, err := os.ReadFile(src)
		if err != nil {
			return err
		}
		share := filepath.Join(version, "sandbox-source")
		if err = os.Mkdir(share, 0700); err != nil {
			return err
		}
		if err = os.WriteFile(filepath.Join(share, "OpenUltron.exe"), installer, 0600); err != nil {
			return err
		}
	}
	fmt.Println("Downloading Python 3.12 and desktop, browser and voice dependencies. Keep this window open.")
	if err = run(dir, "uv.exe", "sync", "--frozen", "--managed-python", "--python", "3.12", "--no-dev", "--extra", "desktop", "--extra", "voice", "--extra", "ultron-desktop", "--extra", "browser"); err != nil {
		return fmt.Errorf("dependency installation failed: %w", err)
	}
	python := filepath.Join(".venv", "Scripts", "python.exe")
	if err = run(dir, python, "-m", "ultron.launcher", "--shortcut"); err != nil {
		fmt.Println("Shortcut creation failed. Launch manually with", filepath.Join(dir, "Start Ultron.cmd"))
	}
	return run(dir, python, "-m", "ultron.launcher")
}

func main() {
	if err := setup(); err != nil {
		fmt.Fprintln(os.Stderr, "OpenUltron:", err)
		if len(os.Args) == 1 || os.Args[1] == "--guest" {
			fmt.Println("Press Enter to close.")
			fmt.Scanln()
		}
		os.Exit(1)
	}
}
