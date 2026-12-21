#!/bin/zsh
# One launch only. Use the same signed app and profile as a normal launch.
set -eu
app="$HOME/Desktop/Mono Browser.app/Contents/MacOS/Mono Browser"
if [[ ! -x "$app" ]]; then
  print -u2 '데스크톱에서 Mono Browser.app을 찾을 수 없습니다.'
  exit 1
fi
if /usr/bin/pgrep -x 'Mono Browser' >/dev/null; then
  print -u2 '실행 중인 Mono Browser를 완전히 종료한 뒤 다시 실행하세요.'
  exit 1
fi
exec "$app" --js-flags=--max-semi-space-size=64 --mute-audio --disable-audio-output "$@"
