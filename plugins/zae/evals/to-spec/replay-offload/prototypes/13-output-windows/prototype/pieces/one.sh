# 4 minutes of numbered lines beside a service, then exit 7 after a line without a line end.
exec 3<>/dev/tcp/localhost/6379; printf 'PING\r\n' >&3; echo "redis says $(head -1 <&3)"
for n in $(seq 240); do
  if ((n % 2)); then echo "n=$n t=$(date +%s.%N)"; else echo "n=$n t=$(date +%s.%N)" >&2; fi
  sleep 1
done
printf 'last words, no line end t=%s' "$(date +%s.%N)"; exit 7
