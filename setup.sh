#!/bin/bash -e

function prompt()
{
    echo -e "\e[32m$*\e[0m"
}

function execute()
{
    if [[ $EUID == 0 ]]; then
        eval "$*"
    else
        eval "sudo $*"
    fi
}

function check_os()
{
    source /etc/os-release
    OS=$ID

    echo $OS
}

function check_directory()
{
    DIRECTORY=$(pwd)

    if [[ -e $DIRECTORY/configs/setup.sh ]]; then
        DIRECTORY=$DIRECTORY/configs
    fi

    if [[ ! -e $DIRECTORY/setup.sh ]]; then
        prompt "Cannot Find 'setup.sh'\n" >&2

        exit 1
    fi

    echo $DIRECTORY
}

function get_permission()
{
    if [[ $EUID == 0 ]]; then
        prompt "Run as super user ..."
    else
        prompt "Run as $(whoami) ..."

        prompt "Get Permission ..."
        sudo printf ""
        prompt "Get Permission Done"
    fi
}

function basic_update_upgrade()
{
    OS=$1

    prompt "Basic Update & Upgrade ..."

    case $OS in
        ubuntu)
            execute 'apt update'
            execute 'apt -y upgrade'
            execute 'apt -y autoremove'

            ;;
        arch)
            execute 'pacman -Syyuu --noconfirm'
            execute 'pacman -Scc --noconfirm'

            ;;
        *)
            ;;
    esac

    prompt "Basic Update & Upgrade Done\n"
}

function install_packages()
{
    OS=$1

    prompt "Install Packages ..."

    case $OS in
        ubuntu)
            execute 'apt install -y zsh gcc git bat btop tree wget curl jq direnv diffutils unzip fd-find ripgrep python3-pip python3-venv gnupg ca-certificates'
            mkdir -vp ~/.local/bin
            ln -sf $(which batcat) ~/.local/bin/bat

            FZF_VERSION=$(basename $(curl -fsSLI -o /dev/null -w '%{url_effective}' https://github.com/junegunn/fzf/releases/latest))
            curl -fLO https://github.com/junegunn/fzf/releases/download/${FZF_VERSION}/fzf-${FZF_VERSION#v}-linux_amd64.tar.gz
            tar -xzf fzf-${FZF_VERSION#v}-linux_amd64.tar.gz -C ~/.local/bin
            rm fzf-${FZF_VERSION#v}-linux_amd64.tar.gz

            execute 'mkdir -vp /etc/apt/keyrings'
            curl -fsSL https://deb.nodesource.com/gpgkey/nodesource-repo.gpg.key > nodesource-repo.gpg.key
            execute 'gpg --yes -o /etc/apt/keyrings/nodesource.gpg --dearmor nodesource-repo.gpg.key'
            rm nodesource-repo.gpg.key
            echo "deb [signed-by=/etc/apt/keyrings/nodesource.gpg] https://deb.nodesource.com/node_24.x nodistro main" > nodesource.list
            execute 'mv nodesource.list /etc/apt/sources.list.d/nodesource.list'
            execute 'apt update'
            execute 'apt install -y nodejs'

            curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
            source ~/.cargo/env

            ;;
        arch)
            execute 'pacman -S --needed zsh gcc git bat fzf btop tree wget curl jq direnv diffutils unzip fd ripgrep python-pip python-virtualenv nodejs npm rust --noconfirm'

            ;;
        *)
            ;;
    esac

    prompt "Install Packages Done\n"
}

function install_tools()
{
    prompt "Install Tools ..."

    mkdir -vp ~/.local/bin

    for TOOL in git-graph track monitor; do
        cargo install --force --locked --git https://github.com/adkevin3307/$TOOL --root ~/.local
    done

    prompt "Install Tools Done\n"
}

function install_omz()
{
    DIRECTORY=$1

    prompt "Install oh-my-zsh ..."

    rm -vrf ~/.oh-my-zsh
    sh -c "$(curl -fsSL https://raw.githubusercontent.com/robbyrussell/oh-my-zsh/master/tools/install.sh)" "" --unattended
    git clone --depth=1 https://github.com/romkatv/powerlevel10k.git ~/.oh-my-zsh/custom/themes/powerlevel10k
    git clone https://github.com/zsh-users/zsh-syntax-highlighting ~/.oh-my-zsh/custom/plugins/zsh-syntax-highlighting
    git clone https://github.com/zsh-users/zsh-autosuggestions ~/.oh-my-zsh/custom/plugins/zsh-autosuggestions
    cp -vf $DIRECTORY/.zshrc ~
    cp -vf $DIRECTORY/.p10k.zsh ~

    if [[ $(getent passwd $(whoami) | cut -d: -f7) == */zsh ]]; then
        prompt "Login Shell Is Already zsh"
    elif grep -q "^$(whoami):" /etc/passwd; then
        execute 'chsh -s /usr/bin/zsh $(whoami)'
    else
        prompt "Login Shell Is Managed Outside /etc/passwd, Set It to /usr/bin/zsh There"
    fi

    prompt "Install oh-my-zsh Done\n"
}

function install_tmux()
{
    OS=$1
    DIRECTORY=$2

    prompt "Install tmux ..."

    case $OS in
        ubuntu)
            execute 'apt install -y libevent-dev libncurses-dev pkg-config bison make'

            TMUX_VERSION=$(basename $(curl -fsSLI -o /dev/null -w '%{url_effective}' https://github.com/tmux/tmux/releases/latest))
            curl -fLO https://github.com/tmux/tmux/releases/download/${TMUX_VERSION}/tmux-${TMUX_VERSION}.tar.gz
            tar -xzf tmux-${TMUX_VERSION}.tar.gz
            cd tmux-${TMUX_VERSION}
            ./configure --prefix=$HOME/.local
            make
            make install
            cd ..
            rm -rf tmux-${TMUX_VERSION} tmux-${TMUX_VERSION}.tar.gz

            ;;
        arch)
            execute 'pacman -S --needed tmux --noconfirm'

            ;;
        *)
            ;;
    esac

    rm -vrf ~/.tmux
    git clone https://github.com/tmux-plugins/tpm ~/.tmux/plugins/tpm
    cp -vf $DIRECTORY/.tmux.conf ~
    mkdir -vp ~/.config/tmux/plugins/tmux-which-key
    cp -vf $DIRECTORY/tmux-which-key.yaml ~/.config/tmux/plugins/tmux-which-key/config.yaml
    ~/.tmux/plugins/tpm/bin/install_plugins

    prompt "Install tmux Done\n"
}

function install_editor()
{
    OS=$1
    DIRECTORY=$2
    TARGET_EDITOR=$3

    prompt "Install $TARGET_EDITOR ..."

    case $TARGET_EDITOR in
        vim)
            case $OS in
                ubuntu)
                    execute 'apt install -y vim'

                    ;;
                arch)
                    execute 'pacman -S --needed vim --noconfirm'

                    ;;
                *)
                    ;;
            esac

            mkdir -vp ~/.vim
            cp -vf $DIRECTORY/coc-settings.json ~/.vim
            cp -vf $DIRECTORY/.vimrc ~

            ;;
        nvim)
            case $OS in
                ubuntu)
                    curl -fLO https://github.com/neovim/neovim/releases/latest/download/nvim-linux-x86_64.tar.gz
                    mkdir -vp ~/.local/bin ~/.local/opt
                    rm -rf ~/.local/opt/nvim-linux-x86_64
                    tar -xzf nvim-linux-x86_64.tar.gz -C ~/.local/opt
                    rm nvim-linux-x86_64.tar.gz
                    ln -sf ~/.local/opt/nvim-linux-x86_64/bin/nvim ~/.local/bin/nvim
                    execute 'apt install -y --no-install-recommends python3-pynvim'
                    cargo install --force --locked tree-sitter-cli --root ~/.local
                    rustup component add rust-src

                    ;;
                arch)
                    execute 'pacman -S --needed neovim python-pynvim tree-sitter-cli rust-src --noconfirm'

                    ;;
                *)
                    ;;
            esac

            until rm -vrf ~/.config/nvim ~/.local/share/nvim ~/.local/state/nvim ~/.cache/nvim; do
                prompt "Cannot Remove Old nvim, Close It and Press Enter to Try Again ..." >&2
                read -r
            done

            mkdir -vp ~/.config/nvim
            cp -vf $DIRECTORY/init.lua ~/.config/nvim
            cp -vrf $DIRECTORY/lua ~/.config/nvim
            mkdir -vp ~/.config/ty
            cp -vf $DIRECTORY/ty.toml ~/.config/ty
            mkdir -vp ~/.config/ruff
            cp -vf $DIRECTORY/ruff.toml ~/.config/ruff
            cp -vf $DIRECTORY/.clang-format ~

            ;;
        *)
            ;;
    esac

    prompt "Copy $TARGET_EDITOR Settings Done, Remember to RUN $TARGET_EDITOR to Finish Install\n"
}

function merge_settings()
{
    jq -s '
        def others: map(.hooks |= map(select((.command // "") | contains("hooks/diagnostics.py") | not)) | select(.hooks != []));

        .[0] * .[1] + {hooks: (reduce (((.[0].hooks // {}) | map_values(others)), .[1].hooks | to_entries[]) as $e ({}; .[$e.key] += $e.value))}
    ' $1 $2
}

function install_agent()
{
    DIRECTORY=$1
    TARGET_AGENT=$2

    prompt "Install $TARGET_AGENT Settings ..."

    case $TARGET_AGENT in
        claude)
            mkdir -vp ~/.claude/skills ~/.claude/diagnostics
            cp -vf $DIRECTORY/claude/CLAUDE.md ~/.claude
            cp -vf $DIRECTORY/claude/statusline-command.sh ~/.claude
            cp -vrf $DIRECTORY/claude/hooks ~/.claude
            cp -vrf $DIRECTORY/claude/skills/* ~/.claude/skills

            if [[ ! -s ~/.claude/settings.json ]]; then
                echo "{}" > ~/.claude/settings.json
            fi

            if merge_settings ~/.claude/settings.json $DIRECTORY/claude/settings.json > ~/.claude/settings.json.new; then
                mv -vf ~/.claude/settings.json.new ~/.claude/settings.json
            else
                rm -f ~/.claude/settings.json.new
                prompt "Cannot Merge ~/.claude/settings.json, Fix It and RUN setup.sh Again\n" >&2

                exit 1
            fi

            ;;
        *)
            ;;
    esac

    prompt "Copy $TARGET_AGENT Settings Done, Remember to RUN /sync-languages in $TARGET_AGENT to Finish Install\n"
}

while [[ $# -gt 0 ]]; do
    KEY=$1

    case $1 in
        -e | --editor)
            TARGET_EDITOR=$2

            shift
            shift
            ;;
        -a | --agent)
            TARGET_AGENT=$2

            shift
            shift
            ;;
        *)
            shift
            ;;
    esac
done

if [[ -z $TARGET_EDITOR ]]; then
    prompt "Set default editor to nvim ..."

    TARGET_EDITOR="nvim"
fi

if [[ $TARGET_EDITOR != "vim" && $TARGET_EDITOR != "nvim" ]]; then
    prompt "Editor $TARGET_EDITOR not defined\n"

    exit 1
fi

if [[ -z $TARGET_AGENT ]]; then
    prompt "Skip agent settings, use --agent claude to install them ..."
fi

if [[ -n $TARGET_AGENT && $TARGET_AGENT != "claude" ]]; then
    prompt "Agent $TARGET_AGENT not defined\n"

    exit 1
fi

DIRECTORY=$(check_directory) || exit 1
OS=$(check_os)
PATH="$HOME/.local/bin:$PATH"

prompt "Repository Path: $DIRECTORY, OS: $OS\n"

get_permission
basic_update_upgrade $OS

install_packages $OS
install_tools

install_omz $DIRECTORY
install_tmux $OS $DIRECTORY

install_editor $OS $DIRECTORY $TARGET_EDITOR

if [[ -n $TARGET_AGENT ]]; then
    install_agent $DIRECTORY $TARGET_AGENT
fi
