-- Stream Deck이 여는 앱 본체. 번들된 run.sh를 백그라운드로 띄우고 바로 끝난다.
on run
	do shell script quoted form of POSIX path of (path to resource "run.sh") & " >/dev/null 2>&1 &"
end run
