$root = Split-Path -Parent $PSScriptRoot
$py = if ($env:PYTHON) { $env:PYTHON } else { "python" }
$out = "$root\results\lzd_real"
while ($true) {
  $busy = Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -match 'run_repro' }
  if (-not $busy) { break }
  Start-Sleep -Seconds 60
}
$a = @("$root\code\run_repro.py","--pred_dir",$out,"--train","$root\data\processed\real_bin_set_full.5.train.npz","--test","$root\data\processed\real_bin_set_full.5.test.npz","--runs_dir","$root\runs","--epochs","5","--n_exp","5","--threads","6","--order","X-learner,X-learner+PS")
& $py @a *>> "$out\console_C.log"
