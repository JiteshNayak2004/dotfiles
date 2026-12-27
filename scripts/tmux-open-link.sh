#!/usr/bin/env bash
# Pick a URL or a file path from a tmux pane's scrollback and open it with xdg-open.
#   dotfiles-tmux-open-link [PANE_ID]   popup picker (bound to prefix u in .tmux.conf)
#   dotfiles-tmux-open-link --list      print the links found in stdin, newest first
set -euo pipefail

url_re='(https?|file)://[^][:space:]<>"`()'"'"']+'
path_re='(~|/)[[:alnum:]_.~/+-]*\.(html?|pdf|png|svg|jpe?g|gif)'

# Links in stdin, newest first, one per line; file:// URLs and ~ become plain paths, and
# paths are kept only if the file exists.
find_links() {
    grep -oE "$url_re|$path_re" |
        sed -E 's/[].,;:!?]+$//; s|^file://||; s|^~|'"$HOME"'|' |
        tac | awk '!seen[$0]++' |
        while IFS= read -r link; do
            if [[ $link == /* ]]; then
                [[ -f $link ]] && printf '%s\n' "$link"
            else
                printf '%s\n' "$link"
            fi
        done
}

if [[ ${1-} == --list ]]; then
    find_links
    exit 0
fi

pane=${1-}
[[ $pane =~ ^%[0-9]+$ ]] || pane=$(tmux display-message -p '#{pane_id}')

links=$(tmux capture-pane -p -J -S -5000 -t "$pane" | find_links || true)
if [[ -z $links ]]; then
    tmux display-message "No links or openable files in this pane"
    exit 0
fi

selected=$(printf '%s\n' "$links" | sed "s|^$HOME|~|" |
    fzf --reverse --prompt='open> ' --header='Enter: open in browser/viewer') || exit 0
selected=${selected/#\~/$HOME}
setsid -f xdg-open "$selected" >/dev/null 2>&1
