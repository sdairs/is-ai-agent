#!/bin/sh
set -eu

REPO="sdairs/is-ai-agent"
BIN_NAME="is-ai-agent"
TMP_DIR=""

log() {
    printf '%s\n' "$*"
}

err() {
    printf 'error: %s\n' "$*" >&2
}

die() {
    err "$*"
    exit 1
}

cleanup() {
    if [ -n "${TMP_DIR:-}" ] && [ -d "$TMP_DIR" ]; then
        rm -rf "$TMP_DIR"
    fi
}

need_cmd() {
    if ! command -v "$1" >/dev/null 2>&1; then
        die "required command '$1' was not found in PATH"
    fi
}

detect_target() {
    os="$(uname -s)"
    arch="$(uname -m)"

    case "$os" in
        Darwin) target_os="apple-darwin" ;;
        Linux) target_os="unknown-linux-musl" ;;
        MINGW* | MSYS* | CYGWIN* | Windows_NT)
            die "unsupported OS '$os': download the Windows .zip archive from https://github.com/${REPO}/releases or install via 'cargo install ${BIN_NAME}' / 'mise use -g github:${REPO}'"
            ;;
        *)
            die "unsupported OS '$os' (supported: Darwin, Linux)"
            ;;
    esac

    case "$arch" in
        x86_64 | amd64) target_arch="x86_64" ;;
        arm64 | aarch64) target_arch="aarch64" ;;
        *)
            die "unsupported architecture '$arch' (supported: x86_64, aarch64/arm64)"
            ;;
    esac

    printf '%s-%s\n' "$target_arch" "$target_os"
}

resolve_tag() {
    if [ -n "${IS_AI_AGENT_VERSION:-}" ]; then
        raw_ver="${IS_AI_AGENT_VERSION}"
        case "$raw_ver" in
            *[!A-Za-z0-9._+-]*)
                die "invalid IS_AI_AGENT_VERSION '$raw_ver'"
                ;;
        esac
        printf 'v%s\n' "${raw_ver#v}"
        return 0
    fi

    latest_url="https://github.com/${REPO}/releases/latest"
    effective_url=""
    if effective_url="$(curl -fsSLI -o /dev/null -w '%{url_effective}' "$latest_url" 2>/dev/null)"; then
        case "$effective_url" in
            */releases/tag/*)
                tag="${effective_url##*/releases/tag/}"
                tag="${tag%%\?*}"
                tag="${tag%%#*}"
                tag="${tag%/}"
                if [ -n "$tag" ]; then
                    printf '%s\n' "$tag"
                    return 0
                fi
                ;;
        esac
    fi

    # Fall back to the GitHub API if redirect resolution fails.
    api_url="https://api.github.com/repos/${REPO}/releases/latest"
    if api_body="$(curl -fsSL -H 'Accept: application/vnd.github+json' "$api_url" 2>/dev/null)"; then
        tag="$(printf '%s\n' "$api_body" | sed -n 's/.*"tag_name"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | sed -n '1p')"
        if [ -n "$tag" ]; then
            printf '%s\n' "$tag"
            return 0
        fi
    fi

    die "failed to resolve latest release tag for ${REPO}; set IS_AI_AGENT_VERSION (e.g. IS_AI_AGENT_VERSION=v0.8.0) and retry"
}

sha256_file() {
    file_path="$1"
    if command -v sha256sum >/dev/null 2>&1; then
        sha256sum "$file_path" | awk '{print $1}' | tr 'A-F' 'a-f'
    elif command -v shasum >/dev/null 2>&1; then
        shasum -a 256 "$file_path" | awk '{print $1}' | tr 'A-F' 'a-f'
    else
        die "neither 'sha256sum' nor 'shasum' was found in PATH"
    fi
}

parse_checksum_file() {
    checksum_path="$1"
    awk 'NF > 0 { print $1; exit }' "$checksum_path" | tr -d '\r' | tr 'A-F' 'a-f'
}

is_valid_sha256() {
    digest="$1"
    if [ "${#digest}" -ne 64 ]; then
        return 1
    fi
    case "$digest" in
        *[!0-9a-f]*) return 1 ;;
        *) return 0 ;;
    esac
}

main() {
    need_cmd curl
    need_cmd tar
    need_cmd awk
    need_cmd tr
    need_cmd mktemp

    if ! command -v sha256sum >/dev/null 2>&1 && ! command -v shasum >/dev/null 2>&1; then
        die "neither 'sha256sum' nor 'shasum' was found in PATH (required to verify archive checksum)"
    fi

    if [ -n "${IS_AI_AGENT_INSTALL_DIR:-}" ]; then
        install_dir="$IS_AI_AGENT_INSTALL_DIR"
    else
        if [ -z "${HOME:-}" ]; then
            die "HOME is not set; specify IS_AI_AGENT_INSTALL_DIR explicitly"
        fi
        install_dir="${HOME}/.local/bin"
    fi
    # Trim trailing slash (except root "/") for clean PATH checks and messages.
    if [ "$install_dir" != "/" ]; then
        install_dir="${install_dir%/}"
    fi

    target="$(detect_target)"
    tag="$(resolve_tag)"

    archive_base="${BIN_NAME}-${tag}-${target}"
    archive_name="${archive_base}.tar.gz"
    base_url="https://github.com/${REPO}/releases/download/${tag}"
    archive_url="${base_url}/${archive_name}"
    checksum_url="${base_url}/${archive_base}.sha256"
    alt_checksum_url="${base_url}/${archive_name}.sha256"

    trap cleanup EXIT HUP INT TERM
    TMP_DIR="$(mktemp -d)"

    archive_path="${TMP_DIR}/${archive_name}"
    checksum_path="${TMP_DIR}/${archive_base}.sha256"
    extract_dir="${TMP_DIR}/extract"

    log "Downloading ${BIN_NAME} ${tag} (${target})..."
    if ! curl -fsSL "$archive_url" -o "$archive_path"; then
        die "failed to download ${archive_url}"
    fi

    if ! curl -fsSL "$checksum_url" -o "$checksum_path" 2>/dev/null; then
        if ! curl -fsSL "$alt_checksum_url" -o "$checksum_path"; then
            die "failed to download SHA-256 checksum from ${checksum_url}"
        fi
    fi

    expected_sha="$(parse_checksum_file "$checksum_path")"
    if ! is_valid_sha256 "$expected_sha"; then
        die "invalid SHA-256 checksum content in downloaded checksum file"
    fi

    actual_sha="$(sha256_file "$archive_path")"
    if [ "$actual_sha" != "$expected_sha" ]; then
        err "SHA-256 checksum mismatch for ${archive_name}!"
        err "  expected: ${expected_sha}"
        err "  actual:   ${actual_sha}"
        exit 1
    fi

    mkdir -p "$extract_dir"
    tar -xzf "$archive_path" -C "$extract_dir"

    extracted_bin="${extract_dir}/${BIN_NAME}"
    if [ ! -f "$extracted_bin" ]; then
        die "archive ${archive_name} did not contain expected '${BIN_NAME}' binary"
    fi

    mkdir -p "$install_dir"
    staged_bin="${install_dir}/.${BIN_NAME}.tmp.$$"
    dest_bin="${install_dir}/${BIN_NAME}"

    cp "$extracted_bin" "$staged_bin"
    chmod 0755 "$staged_bin"
    mv -f "$staged_bin" "$dest_bin"

    log "Installed ${BIN_NAME} ${tag} to ${dest_bin}"

    case ":${PATH:-}:" in
        *":${install_dir}:"*) ;;
        *)
            log ""
            log "Note: ${install_dir} is not currently in your PATH."
            log "Add it to your shell profile, for example:"
            log "  export PATH=\"${install_dir}:\$PATH\""
            ;;
    esac
}

main "$@"
