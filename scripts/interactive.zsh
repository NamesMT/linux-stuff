# Managed by linux-stuff
# Load after Oh My Zsh. Hosts source this file; image builds append it to .zshrc.
typeset -gU path PATH
if (( $+commands[fnm] && ! $+functions[_fnm_autoload_hook] )); then
  eval "$(fnm env --use-on-cd --shell=zsh)"
fi
() {
  emulate -L zsh -o extendedglob
  # Nested shells inherit the parent's multishell directory. Keep only this shell's.
  if [[ -n ${FNM_MULTISHELL_PATH-} ]]; then
    path=("${(@)path:#(*/fnm_multishells/*~$FNM_MULTISHELL_PATH/bin)}")
  fi
  # A pnpm installed in the active Node must not hide the standalone one.
  if [[ -n ${PNPM_HOME-} && -d $PNPM_HOME/bin ]]; then
    path=("$PNPM_HOME/bin" "${(@)path:#$PNPM_HOME/bin}")
  fi
}

# zsh-autocomplete can rebuild _comps after precmd. Register at ZLE startup
# after its deferred compinit and restore only missing mappings on later lines.
_linux_stuff_completions() {
  emulate -L zsh
  (( ${+_comps} )) || return 0
  local dir="${ZSH_CUSTOM:-$HOME/.oh-my-zsh/custom}/plugins/zsh-completions/src"
  local tool
  [[ -d $dir ]] || return 0
  (( ${fpath[(Ie)$dir]} )) || fpath=("$dir" $fpath)
  for tool in node yarn; do
    if [[ -z ${_comps[$tool]-} && -r $dir/_$tool ]]; then
      autoload -Uz "_$tool"
      _comps[$tool]="_$tool"
    fi
  done
  return 0
}
autoload -Uz add-zle-hook-widget add-zsh-hook
add-zle-hook-widget line-init _linux_stuff_completions
add-zsh-hook precmd _linux_stuff_completions

# Pause `set -x` while the prompt and line editor run, so only commands are traced.
# zsh restores XTRACE when a function returns, so a hook cannot switch it.
# PROMPT_EOL_MARK expands before precmd, and a DEBUG trap runs outside any function.
# Oh My Zsh sets prompt_subst. Never set it here: it would execute text in plain prompts.
if [[ -o prompt_subst ]] && (( ! $+functions[_linux_stuff_xtrace_resume] )); then
  zmodload zsh/parameter
  typeset -gi _linux_stuff_xtrace=0
  PROMPT_EOL_MARK="${PROMPT_EOL_MARK-%B%S%#%s%b}"'${${${options[xtrace]:#off}:+${_linux_stuff_xtrace::=1}${options[xtrace]::=off}}:#*}'
  _linux_stuff_xtrace_resume() {
    (( _linux_stuff_xtrace )) || return 0
    setopt localoptions no_local_traps
    _linux_stuff_xtrace=0
    trap '(( $#funcstack )) || { trap - DEBUG; setopt xtrace }' DEBUG
  }
  add-zsh-hook preexec _linux_stuff_xtrace_resume
fi
