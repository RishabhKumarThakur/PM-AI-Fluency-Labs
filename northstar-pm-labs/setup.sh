#!/usr/bin/env bash
# Copyright (c) Microsoft Corporation.
# SPDX-License-Identifier: MIT
#
# setup.sh
# One-command macOS/Linux/Codespaces bootstrapper for Northstar PM AI Fluency Labs.
# Source this script (`source ./setup.sh --pair-id pair-01`) to keep the venv active.

setup_northstar_env() {
  local pair_id="pair-01"
  local mode="auto"
  local script_dir
  script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

  while [[ $# -gt 0 ]]; do
    case "$1" in
      --pair-id)
        pair_id="${2:-pair-01}"
        shift 2
        ;;
      --mode)
        mode="${2:-auto}"
        shift 2
        ;;
      *)
        pair_id="$1"
        shift
        ;;
    esac
  done

  local clean_pair
  clean_pair="$(printf '%s' "${pair_id}" | tr '[:upper:]' '[:lower:]' | sed -E 's/[^a-z0-9-]+/-/g; s/^-+//; s/-+$//')"
  if [[ -z "${clean_pair}" ]]; then
    clean_pair="pair-01"
  fi

  local env_file="${script_dir}/.env"
  local example_file="${script_dir}/.env.example"
  if [[ ! -f "${env_file}" && -f "${example_file}" ]]; then
    cp "${example_file}" "${env_file}"
  fi

  local resolved_mode="${mode}"
  if [[ "${resolved_mode}" == "auto" ]]; then
    if command -v az >/dev/null 2>&1 && az account show >/dev/null 2>&1 && grep -q 'LAB_MODE="azure"' "${env_file}" 2>/dev/null; then
      resolved_mode="azure"
    else
      resolved_mode="sandbox"
    fi
  fi

  local oai_ep="https://ai-fluency-pm-ns01.openai.azure.com/"
  local oai_model="gpt-5.4-mini"
  local srch_ep="https://srch-fluency-pm-ns01.search.windows.net"
  if [[ -f "${env_file}" ]]; then
    local cur_oai cur_mod cur_srch
    cur_oai="$(grep -E '^AZURE_OPENAI_ENDPOINT=' "${env_file}" | head -n1 | cut -d= -f2- | tr -d '"'"'" || true)"
    cur_mod="$(grep -E '^AZURE_OPENAI_MODEL=' "${env_file}" | head -n1 | cut -d= -f2- | tr -d '"'"'" || true)"
    cur_srch="$(grep -E '^AZURE_SEARCH_ENDPOINT=' "${env_file}" | head -n1 | cut -d= -f2- | tr -d '"'"'" || true)"
    [[ -n "${cur_oai}" ]] && oai_ep="${cur_oai}"
    [[ -n "${cur_mod}" ]] && oai_model="${cur_mod}"
    [[ -n "${cur_srch}" ]] && srch_ep="${cur_srch}"
  fi

  cat > "${env_file}" <<EOF
# Mode: "sandbox" runs 100% locally; "azure" connects to live Azure OpenAI + Azure AI Search.
LAB_MODE="${resolved_mode}"

AZURE_OPENAI_ENDPOINT="${oai_ep}"
AZURE_OPENAI_MODEL="${oai_model}"

AZURE_SEARCH_ENDPOINT="${srch_ep}"
PAIR_ID="${clean_pair}"
AZURE_SEARCH_INDEX_NAME="idx-${clean_pair}-runbooks"
EOF

  printf "[1/3] Updated .env -> PAIR_ID='%s', INDEX='idx-%s-runbooks', LAB_MODE='%s'\n" \
    "${clean_pair}" "${clean_pair}" "${resolved_mode}"

  local venv_dir="${HOME}/.cache/northstar-pm-venv"
  mkdir -p "$(dirname "${venv_dir}")"
  if [[ ! -x "${venv_dir}/bin/python" ]]; then
    printf "[2/3] Creating Python virtual environment at %s...\n" "${venv_dir}"
    python3 -m venv "${venv_dir}"
    if [[ "${resolved_mode}" == "azure" ]]; then
      "${venv_dir}/bin/pip" install --upgrade pip --quiet
      "${venv_dir}/bin/pip" install -r "${script_dir}/requirements.txt"
    else
      "${venv_dir}/bin/pip" install -r "${script_dir}/requirements.txt" >/dev/null 2>&1 || \
        printf "[2/3] Offline Sandbox Mode ready using Python standard library.\n"
    fi
  else
    printf "[2/3] Virtual environment ready at %s\n" "${venv_dir}"
  fi

  # shellcheck disable=SC1091
  source "${venv_dir}/bin/activate"

  if [[ "${resolved_mode}" == "azure" ]]; then
    if ! az account show >/dev/null 2>&1; then
      az login >/dev/null
    fi
    printf "[3/3] Azure CLI authenticated.\n"
  else
    printf "[3/3] Offline Sandbox Mode active (pass '--mode azure' for live Azure).\n"
  fi

  export PYTHONIOENCODING="utf-8"
  printf "\nReady! Run: python -m scripts.check_connection\n"
}

setup_northstar_env "$@"
