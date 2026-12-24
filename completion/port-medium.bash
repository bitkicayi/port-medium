# bash completion for port-medium (and its nickname, medium)

_port_medium_ports() {
    local d t names=()
    for d in /sys/class/tty/*/device; do
        t=${d%/device}; t=${t##*/}
        [[ -r /sys/class/tty/$t/type && $(< "/sys/class/tty/$t/type") == 0 ]] && continue
        [[ $(readlink -f "$d") == */serial8250 ]] && continue
        names+=("$t")
    done
    # names given with `port-medium name`
    if [[ -r /etc/udev/rules.d/99-port-medium.rules ]]; then
        names+=($(sed -n 's/.*SYMLINK+="\([^"]*\)".*/\1/p' /etc/udev/rules.d/99-port-medium.rules))
    fi
    printf '%s\n' "${names[@]}"
}

_port_medium() {
    local cur prev cmd i
    cur=${COMP_WORDS[COMP_CWORD]}
    prev=${COMP_WORDS[COMP_CWORD-1]}
    local commands="list ls listen monitor baud name free watch doctor"
    cmd=""
    for ((i = 1; i < COMP_CWORD; i++)); do
        case ${COMP_WORDS[i]} in
            --lang) ((i++)) ;;
            -*) ;;
            *) cmd=${COMP_WORDS[i]}; break ;;
        esac
    done

    case $prev in
        --lang) COMPREPLY=($(compgen -W "en tr" -- "$cur")); return ;;
        --eol) COMPREPLY=($(compgen -W "lf crlf cr none" -- "$cur")); return ;;
        -b|--baud) COMPREPLY=($(compgen -W "9600 19200 38400 57600 74880 115200 230400 460800 921600" -- "$cur")); return ;;
        --log|--elf) COMPREPLY=($(compgen -f -- "$cur")); return ;;
        --patience|-g|--grep|--exec) return ;;
        --forget)
            [[ -r /etc/udev/rules.d/99-port-medium.rules ]] &&
                COMPREPLY=($(compgen -W "$(sed -n 's/.*SYMLINK+="\([^"]*\)".*/\1/p' /etc/udev/rules.d/99-port-medium.rules)" -- "$cur"))
            return ;;
    esac

    local common="--lang --demo -h --help"
    if [[ -z $cmd ]]; then
        COMPREPLY=($(compgen -W "$commands $common --version" -- "$cur"))
        return
    fi
    local opts
    case $cmd in
        list|ls) opts="--json" ;;
        listen|monitor) opts="-b --baud --reset -t --time --hex -g --grep --elf --log -f --follow --eol --no-input" ;;
        baud) opts="--reset --patience --json" ;;
        name) opts="--forget --dry-run -y --yes" ;;
        free) opts="-y --yes" ;;
        watch) opts="--json --exec" ;;
        doctor) opts="--json" ;;
        *) opts="" ;;
    esac
    if [[ $cur == -* ]]; then
        COMPREPLY=($(compgen -W "$opts $common" -- "$cur"))
    elif [[ $cmd =~ ^(listen|monitor|baud|name|free)$ ]]; then
        COMPREPLY=($(compgen -W "$(_port_medium_ports)" -- "$cur"))
    fi
}

complete -F _port_medium port-medium medium
