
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
autoload -Uz add-zle-hook-widget
add-zle-hook-widget line-init _linux_stuff_completions
autoload -Uz add-zsh-hook
add-zsh-hook precmd _linux_stuff_completions
