# Publishing & Automating `crawlband-bin` on the AUR (Arch / Omarchy)

CrawlBand's GitHub Actions workflow (`.github/workflows/ci-and-release.yml`) automatically builds a native Arch package (`crawlband-bin-<ver>-1-x86_64.pkg.tar.zst`) on every `v*` release tag, AND can automatically update the **`crawlband-bin`** AUR package so Arch and Omarchy users get seamless updates via `omarchy-pkg-aur-add crawlband-bin` and `omarchy-update` / `yay -Syu`.

## One-Time 5-Minute AUR Setup

1. **Create an AUR account** at `https://aur.archlinux.org/register` (if you don't already have one).
2. **Generate a dedicated ed25519 SSH key for CI publishing**:
   ```bash
   ssh-keygen -t ed25519 -f ~/.ssh/crawlband-aur -C "crawlband-aur-ci" -N ""
   ```
3. **Add the public key (`~/.ssh/crawlband-aur.pub`)** to your AUR account profile at `https://aur.archlinux.org/account/`.
4. **Reserve the `crawlband-bin` package base** (one-time initial push or let CI do it once the secret is added):
   ```bash
   git clone ssh://aur@aur.archlinux.org/crawlband-bin.git /tmp/aur-crawlband-bin
   ```
5. **Add two GitHub repository secrets** in `MattyGPT/crawlband` -> **Settings -> Secrets and variables -> Actions**:
   - `AUR_SSH_PRIVATE_KEY`: Contents of `~/.ssh/crawlband-aur`
   - `AUR_USERNAME` *(optional)*: Your AUR git commit author name (defaults to `CrawlBand Release Bot`)
   - `AUR_EMAIL` *(optional)*: Your AUR git commit email

Once `AUR_SSH_PRIVATE_KEY` is configured, every future `git tag vX.Y.Z && git push origin vX.Y.Z` will:
1. Build and upload `crawlband-vX.Y.Z-linux-x86_64.tar.gz` and `crawlband-bin-X.Y.Z-1-x86_64.pkg.tar.zst` to GitHub Releases.
2. Compute the exact SHA256 of the published Linux tarball.
3. Render `packaging/aur/PKGBUILD.in` and `packaging/aur/.SRCINFO.in` with the new version & SHA256.
4. Push directly to `ssh://aur@aur.archlinux.org/crawlband-bin.git`!

## User Install Commands (Arch / Omarchy)

- **Native `.pkg.tar.zst` (works immediately from GitHub Releases)**:
  ```bash
  sudo pacman -U crawlband-bin-1.0.1-1-x86_64.pkg.tar.zst
  ```
- **AUR (auto-updates via `omarchy-update` / `yay -Syu`)**:
  ```bash
  omarchy-pkg-aur-add crawlband-bin
  # or: yay -S crawlband-bin
  ```
- **Zero-sudo 1-line user install**:
  ```bash
  curl -fsSL https://crawlband.org/install.sh | sh
  ```
