# How busy the receiver, the program that talks to the SDR and the decoders are, over six seconds.
# Run it on the machine the receiver runs on.
# the second sample of top is an average over the time between the two
top -b -d 6 -n 2 -w 200 | awk '
  /^top -/ { n++ }
  n == 2 && /^%Cpu/ { idle = $8 }
  n == 2 && /openwebrx.py|python3/ && $9 + 0 > 0.9 { py += $9 }
  n == 2 && /soapy_connector/ { conn += $9 }
  n == 2 && /dsd-fme/ { dsd += $9; ndsd++ }
  END { printf "receiver %.0f%%  connector %.0f%%  dsd-fme %.0f%% (%d processes)  whole machine busy %.0f%% of 2 cores\n", py, conn, dsd, ndsd, 100 - idle }'
