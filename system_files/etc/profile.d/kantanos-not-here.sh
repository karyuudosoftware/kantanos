# KantanOS: typing snap, apt, apt-get, pacman, zypper, add-apt-repository or dpkg (other Linux systems' app installers)
# says what to do instead of "command not found". Only when typed: they are not commands, so
# install scripts don't mistake KantanOS for another Linux.
# Bazzite's dnf-dummy.sh points apt, pacman and yum at its dnf, which only prints an error and
# opens a web page on "install": undo that, so yum reaches KantanOS's dnf (shims/dnf: installs
# the KantanOS way) and apt/pacman get the message below.
unalias apt pacman yum 2>/dev/null
if [ -n "$BASH_VERSION" ] && ! declare -F command_not_found_handle >/dev/null; then
    command_not_found_handle() {
        case "$1" in
            snap|apt|apt-get|apt-cache|aptitude|nala|pacman|yay|paru|zypper|emerge|add-apt-repository|apt-key|dpkg)
                /usr/libexec/kantanos/shims/not-here "$@"; return 127 ;;
        esac
        printf 'bash: %s: command not found\n' "$1" >&2
        return 127
    }
fi
