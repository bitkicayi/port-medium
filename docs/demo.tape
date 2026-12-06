# the séance gif. run from the repo root: make demo
# the boards are --demo: a made-up desk, nothing on your machine is opened or touched.

Output docs/demo.gif

Set Shell "bash"
Set FontSize 15
Set Width 1240
Set Height 760
Set Padding 18
Set Theme "Catppuccin Mocha"
Set TypingSpeed 50ms

Hide
Type "export PM_LANG=en PS1='$ ' && alias port-medium='python3 -m port_medium' && clear"
Enter
Show

Type "port-medium --demo"
Sleep 300ms
Enter
Sleep 5s
Type "clear"
Enter

Type "port-medium baud ttyUSB1 --demo"
Sleep 300ms
Enter
Sleep 4.5s

Type "port-medium listen ball-balancer --time --demo"
Sleep 300ms
Enter
Sleep 4.5s
Type "clear"
Enter

Type "port-medium name ttyUSB1 nano --dry-run --demo"
Sleep 300ms
Enter
Sleep 4s

Type "port-medium doctor --demo"
Sleep 300ms
Enter
Sleep 6s
