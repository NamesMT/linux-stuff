
# zsh-autocomplete may defer compinit until the first prompt.
_linux_stuff_completions() {
  (( $+functions[compdef] )) || return 0
  local dir="${ZSH_CUSTOM:-$HOME/.oh-my-zsh/custom}/plugins/zsh-completions/src"
  [[ -d $dir ]] || return 0
  (( ${fpath[(Ie)$dir]} )) || fpath=("$dir" $fpath)
  local tool
  for tool in node yarn; do
    if [[ -r $dir/_$tool ]]; then
      autoload -Uz "_$tool"
      compdef "_$tool" "$tool"
    fi
  done
  add-zsh-hook -d precmd _linux_stuff_completions
}
autoload -Uz add-zsh-hook
add-zsh-hook precmd _linux_stuff_completions
