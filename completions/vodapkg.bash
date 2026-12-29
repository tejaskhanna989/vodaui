# bash completion for vodapkg
_vodapkg_completion() {
    local cur prev words cword
    _init_completion || return
    local commands="pack device app keygen"
    local app_cmds="install update list uninstall logs"
    local device_cmds="list info"
    local opts="--version --json --service --mtp --device --allow-unsigned --sign --no-sign --key --signer --target --output --install --help"

    if [[ ${cword} -eq 1 ]]; then
        COMPREPLY=( $(compgen -W "${commands} ${opts}" -- "${cur}") )
        return
    fi
    case "${words[1]}" in
        app)
            if [[ ${cword} -eq 2 ]]; then
                COMPREPLY=( $(compgen -W "${app_cmds} ${opts}" -- "${cur}") )
            else
                COMPREPLY=( $(compgen -f -- "${cur}") )
            fi
            ;;
        device)
            COMPREPLY=( $(compgen -W "${device_cmds} ${opts}" -- "${cur}") )
            ;;
        pack)
            if [[ ${cur} == -* ]]; then
                COMPREPLY=( $(compgen -W "${opts}" -- "${cur}") )
            else
                COMPREPLY=( $(compgen -d -- "${cur}") )
            fi
            ;;
        *)
            COMPREPLY=( $(compgen -W "${opts}" -- "${cur}") )
            ;;
    esac
}
complete -F _vodapkg_completion vodapkg
