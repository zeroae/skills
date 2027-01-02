# Prints until it is cancelled. Also a workflow command and a masked value, which a window repeats.
for n in $(seq 720); do
  echo "n=$n t=$(date +%s.%N)"
  [ $n = 20 ] && echo "::warning::printed once by the command"
  [ $n = 30 ] && echo "::add-mask::not-really-a-secret"
  [ $n = 45 ] && echo "the value is not-really-a-secret"
  sleep 1
done
