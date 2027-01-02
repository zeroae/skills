# 5 MB at once, then a quiet minute, then a few lines more.
for n in $(seq 20); do echo "n=$n t=$(date +%s.%N)"; sleep 1; done
python3 -c "
import time
for n in range(21, 50021): print(f'n={n} t={time.time():.3f} ' + 'x' * 75)"
sleep 75
for n in $(seq 50021 50030); do echo "n=$n t=$(date +%s.%N)"; sleep 1; done
