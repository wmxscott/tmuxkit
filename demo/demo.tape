Output "@OUTPUT@"
Set Shell "bash"
Set FontFamily "FiraCode Nerd Font Mono"
Set FontSize 22
Set Width 1600
Set Height 900
Set Padding 16
Set Framerate 30
Set Theme "Catppuccin Macchiato"
Set TypingSpeed 45ms

Hide
Type "@TMUX@ attach -t =skylark/main"
Enter
Sleep 2s
Show
Sleep 800ms

Type "wkt new -b storm-alerts --tmux"
Sleep 300ms
Enter
Wait+Screen@15s /storm-alerts ❯/
Sleep 800ms
Type "claude"
Enter
Wait+Screen@15s /auto mode/
Sleep 700ms
Type "Where would storm alerts fit in this app? Three short bullets."
Sleep 300ms
Enter
Sleep 1500ms

Ctrl+A
Type "b"
Wait+Screen@60s /asks:/
Sleep 4500ms
Ctrl+A
Type "b"
Sleep 8s

Ctrl+A
Type "w"
Sleep 2500ms
Type "]"
Sleep 2500ms
Enter
Sleep 2s
Down
Sleep 700ms
Enter
Wait+Screen@60s /[a-z]+ for [0-9]+s · done/
Sleep 2s

Ctrl+A
Type "t"
Sleep 2s
Type "g"
Sleep 4s
Type "q"
Sleep 500ms

Ctrl+A
Type "w"
Sleep 2s
Enter
Sleep 2s
Ctrl+A
Type "b"
Sleep 5s
