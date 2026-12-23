#!/bin/bash

function round_percent()
{
    PERCENT=$1

    if [[ ! $PERCENT =~ ^-?[0-9]+(\.[0-9]+)?$ ]]; then
        PERCENT=0
    fi

    printf '%.0f' "$PERCENT"
}

function pick_color()
{
    PERCENT=${1%.*}

    if [[ -z $PERCENT ]]; then
        PERCENT=0
    fi

    if [[ $PERCENT -ge 80 ]]; then
        printf '\033[31m'
    elif [[ $PERCENT -ge 50 ]]; then
        printf '\033[33m'
    else
        printf '\033[32m'
    fi
}

function draw_bar()
{
    PERCENT=${1%.*}
    SIZE=${2:-10}
    BAR=""

    if [[ -z $PERCENT ]]; then
        PERCENT=0
    fi

    if [[ $PERCENT -gt 100 ]]; then
        PERCENT=100
    fi

    if [[ $PERCENT -lt 0 ]]; then
        PERCENT=0
    fi

    FILLED=$((PERCENT * SIZE / 100))

    for ((INDEX = 0; INDEX < SIZE; INDEX++)); do
        if [[ $INDEX -lt $FILLED ]]; then
            BAR+="█"
        else
            BAR+="░"
        fi
    done

    printf '%s' "$BAR"
}

function show_usage()
{
    LABEL=$1
    PERCENT=$(round_percent "$2")

    printf '%s' " | $LABEL $(pick_color "$PERCENT")$(draw_bar "$PERCENT" 10)$RESET $PERCENT%"
}

function show_reset()
{
    TIMESTAMP=$1
    FORMAT=$2

    if [[ -n $TIMESTAMP ]]; then
        printf '%s' " $(date -d "@$TIMESTAMP" "$FORMAT" 2> /dev/null)"
    fi
}

function find_terminal_width()
{
    TERMINAL_WIDTH=$(stty size 2> /dev/null < /dev/tty | awk '{print $2}')
    PROCESS=$PPID

    while [[ -z $TERMINAL_WIDTH && -n $PROCESS && $PROCESS -gt 1 ]]; do
        TERMINAL=$(ps -o tty= -p "$PROCESS" 2> /dev/null | tr -d ' ')

        if [[ -n $TERMINAL && $TERMINAL != "?" ]]; then
            TERMINAL_WIDTH=$(stty -F "/dev/$TERMINAL" size 2> /dev/null | awk '{print $2}')

            break
        fi

        PROCESS=$(ps -o ppid= -p "$PROCESS" 2> /dev/null | tr -d ' ')
    done

    printf '%s' "${TERMINAL_WIDTH:-${COLUMNS:-0}}"
}

function align_right()
{
    TEXT=$1
    TERMINAL_WIDTH=$2
    VISIBLE=$(printf '%s' "$TEXT" | sed 's/\x1b\[[0-9;]*m//g')
    PADDING=$((TERMINAL_WIDTH - ${#VISIBLE} - MARGIN))

    if [[ $PADDING -gt 0 ]]; then
        printf '%*s' "$PADDING" '' | sed "s/ /$BRAILLE_BLANK/g"
    fi

    printf '%s' "$TEXT"
}

INPUT=$(cat)
RESET='\033[0m'
MARGIN=4
BRAILLE_BLANK='\xe2\xa0\x80'

MODEL=$(echo "$INPUT" | jq -r '.model.display_name // "?"')
EFFORT=$(echo "$INPUT" | jq -r '.effort.level // empty')
CONTEXT=$(echo "$INPUT" | jq -r '.context_window.used_percentage // empty')
FIVE_HOUR=$(echo "$INPUT" | jq -r '.rate_limits.five_hour.used_percentage // empty')
FIVE_HOUR_RESET=$(echo "$INPUT" | jq -r '.rate_limits.five_hour.resets_at // empty')
SEVEN_DAY=$(echo "$INPUT" | jq -r '.rate_limits.seven_day.used_percentage // empty')
SEVEN_DAY_RESET=$(echo "$INPUT" | jq -r '.rate_limits.seven_day.resets_at // empty')

OUTPUT=$MODEL

if [[ -n $EFFORT ]]; then
    OUTPUT+=" | effort $EFFORT"
fi

OUTPUT+=$(show_usage ctx "$CONTEXT")
OUTPUT+=$(show_usage 5h "$FIVE_HOUR")
OUTPUT+=$(show_reset "$FIVE_HOUR_RESET" +%H:%M)
OUTPUT+=$(show_usage 7d "$SEVEN_DAY")
OUTPUT+=$(show_reset "$SEVEN_DAY_RESET" '+%a %d %H:%M')

align_right "$(printf '%b' "$OUTPUT")" "$(find_terminal_width)"
