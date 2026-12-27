# KantanOS: add Darling (/opt/darling/bin) to PATH once the user opts in via kantan-macos setup.
if [ -d /opt/darling/bin ]; then
    case ":${PATH}:" in
        *:/opt/darling/bin:*) ;;
        *) PATH="${PATH}:/opt/darling/bin" ;;
    esac
fi
