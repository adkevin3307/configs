# Enable Powerlevel10k instant prompt. Should stay close to the top of ~/.zshrc.
# Initialization code that may require console input (password prompts, [y/n]
# confirmations, etc.) must go above this block; everything else may go below.

(( ${+commands[direnv]} )) && emulate zsh -c "$(direnv export zsh)"

function update_omz()
{
    zmodload zsh/datetime

    for DIRECTORY in $HOME/.oh-my-zsh/custom/{themes,plugins}/*/.git(N:h); do
        git -C $DIRECTORY pull
    done

    zsh -f $HOME/.oh-my-zsh/tools/upgrade.sh -i
    echo "LAST_EPOCH=$(( EPOCHSECONDS / 86400 ))" >! $HOME/.oh-my-zsh/cache/.zsh-update

    (( ! $+functions[omz] )) || omz reload
}

() {
    local LOCK=$HOME/.oh-my-zsh/log/update.lock LAST_EPOCH=0 OPTION

    [[ -t 0 && -t 1 ]] || return
    zmodload zsh/datetime
    source $HOME/.oh-my-zsh/cache/.zsh-update 2>/dev/null
    (( EPOCHSECONDS / 86400 - LAST_EPOCH >= 13 )) || return

    rmdir $LOCK(N/mh+24) 2>/dev/null
    mkdir $LOCK 2>/dev/null || return

    {
        printf "[oh-my-zsh] Would you like to update? [Y/n] "
        trap '' INT
        read -r -k 1 OPTION
        [[ $OPTION == $'\n' ]] || echo

        case $OPTION in
            [yY$'\n'])
                ( trap - INT; update_omz )
                ;;
            *)
                echo "LAST_EPOCH=$(( EPOCHSECONDS / 86400 ))" >! $HOME/.oh-my-zsh/cache/.zsh-update
                ;;
        esac
    } always {
        trap - INT
        rmdir $LOCK
    }
}

if [[ -r "${XDG_CACHE_HOME:-$HOME/.cache}/p10k-instant-prompt-${(%):-%n}.zsh" ]]; then
  source "${XDG_CACHE_HOME:-$HOME/.cache}/p10k-instant-prompt-${(%):-%n}.zsh"
fi

(( ${+commands[direnv]} )) && emulate zsh -c "$(direnv hook zsh)"

# If you come from bash you might have to change your $PATH.
# export PATH=$HOME/bin:/usr/local/bin:$PATH

# Path to your oh-my-zsh installation.
export ZSH="$HOME/.oh-my-zsh"

# Set name of the theme to load --- if set to "random", it will
# load a random theme each time oh-my-zsh is loaded, in which case,
# to know which specific one was loaded, run: echo $RANDOM_THEME
# See https://github.com/ohmyzsh/ohmyzsh/wiki/Themes
ZSH_THEME="powerlevel10k/powerlevel10k"

# Set list of themes to pick from when loading at random
# Setting this variable when ZSH_THEME=random will cause zsh to load
# a theme from this variable instead of looking in $ZSH/themes/
# If set to an empty array, this variable will have no effect.
# ZSH_THEME_RANDOM_CANDIDATES=( "robbyrussell" "agnoster" )

# Uncomment the following line to use case-sensitive completion.
CASE_SENSITIVE="true"

# Uncomment the following line to use hyphen-insensitive completion.
# Case-sensitive completion must be off. _ and - will be interchangeable.
# HYPHEN_INSENSITIVE="true"

# Uncomment the following line to disable bi-weekly auto-update checks.
DISABLE_AUTO_UPDATE="true"

# Uncomment the following line to automatically update without prompting.
# DISABLE_UPDATE_PROMPT="true"

# Uncomment the following line to change how often to auto-update (in days).
# export UPDATE_ZSH_DAYS=13

# Uncomment the following line if pasting URLs and other text is messed up.
# DISABLE_MAGIC_FUNCTIONS="true"

# Uncomment the following line to disable colors in ls.
# DISABLE_LS_COLORS="true"

# Uncomment the following line to disable auto-setting terminal title.
# DISABLE_AUTO_TITLE="true"

# Uncomment the following line to enable command auto-correction.
# ENABLE_CORRECTION="true"

# Uncomment the following line to display red dots whilst waiting for completion.
# COMPLETION_WAITING_DOTS="true"

# Uncomment the following line if you want to disable marking untracked files
# under VCS as dirty. This makes repository status check for large repositories
# much, much faster.
# DISABLE_UNTRACKED_FILES_DIRTY="true"

# Uncomment the following line if you want to change the command execution time
# stamp shown in the history command output.
# You can set one of the optional three formats:
# "mm/dd/yyyy"|"dd.mm.yyyy"|"yyyy-mm-dd"
# or set a custom format using the strftime function format specifications,
# see 'man strftime' for details.
# HIST_STAMPS="mm/dd/yyyy"

# Would you like to use another custom folder than $ZSH/custom?
# ZSH_CUSTOM=/path/to/new-custom-folder

# Which plugins would you like to load?
# Standard plugins can be found in $ZSH/plugins/
# Custom plugins may be added to $ZSH_CUSTOM/plugins/
# Example format: plugins=(rails git textmate ruby lighthouse)
# Add wisely, as too many plugins slow down shell startup.
plugins=(sudo git zsh-autosuggestions zsh-syntax-highlighting colored-man-pages)

source $ZSH/oh-my-zsh.sh

setopt correct

typeset -U PATH path

if [[ -d "$HOME/.local/bin" ]]; then
    PATH="$HOME/.local/bin:$PATH"
fi

if [[ $(command -v nvim) ]]; then
    export EDITOR="nvim"
elif [[ $(command -v vim) ]]; then
    export EDITOR="vim"
fi

export FZF_DEFAULT_OPTS="--no-bold"
export FZF_CTRL_R_OPTS="--tmux"
export FZF_CTRL_T_OPTS="--tmux --preview '[ -d {} ] && tree -C {} | head -200 || bat --color=always --style=numbers --line-range=:500 {}'"
export FZF_ALT_C_OPTS="--tmux --preview 'tree -C {} | head -200'"

export LS_COLORS="${${LS_COLORS//=01;/=}//;01:/:}"
export GREP_COLORS="mt=31"

zstyle ':completion:*' list-colors "${(s.:.)LS_COLORS}"
zstyle ':completion:*:*:kill:*:processes' list-colors "=(#b) #([0-9]#) ([0-9a-z-]#)*=34=0=0"

ZSH_HIGHLIGHT_STYLES[unknown-token]="fg=red"
ZSH_HIGHLIGHT_STYLES[comment]="fg=8"

less_termcap[mb]="${fg[red]}"
less_termcap[md]="${fg[red]}"
less_termcap[so]="${fg[yellow]}${bg[blue]}"
less_termcap[us]="${fg[green]}"

# User configuration

# export MANPATH="/usr/local/man:$MANPATH"

# You may need to manually set your language environment
# export LANG=en_US.UTF-8

# Preferred editor for local and remote sessions
# if [[ -n $SSH_CONNECTION ]]; then
#   export EDITOR='vim'
# else
#   export EDITOR='mvim'
# fi

# Compilation flags
# export ARCHFLAGS="-arch x86_64"

# Set personal aliases, overriding those provided by oh-my-zsh libs,
# plugins, and themes. Aliases can be placed here, though oh-my-zsh
# users are encouraged to define aliases within the ZSH_CUSTOM folder.
# For a full list of active aliases, run `alias`.
#
# Example aliases
# alias zshconfig="mate ~/.zshrc"
# alias ohmyzsh="mate ~/.oh-my-zsh"

# To customize prompt, run `p10k configure` or edit ~/.p10k.zsh.
[[ ! -f ~/.p10k.zsh ]] || source ~/.p10k.zsh

if [[ $(command -v fzf) ]]; then
    source <(fzf --zsh)
fi

if [[ $(command -v uv) ]] && (( ! ${+_comps[uv]} )); then
    eval "$(uv generate-shell-completion zsh)"
fi
