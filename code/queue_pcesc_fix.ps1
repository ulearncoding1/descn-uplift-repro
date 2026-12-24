$root = Split-Path -Parent $PSScriptRoot
$py = if ($env:PYTHON) { $env:PYTHON } else { "python" }
$train = "$root\data\processed\real_bin_set_full.5.train.npz"
$test  = "$root\data\processed\real_bin_set_full.5.test.npz"
$out   = "$root\results\exp_pcesc"
foreach ($cfg in @(@("PSESC_snip_c05","0.05"), @("PSESC_snip_c20","0.20"))) {
  $name = $cfg[0]; $clip = $cfg[1]
  $args = @("$root\code\pcesc_train.py","--loss","snip","--pi_clip",$clip,"--model_name",$name,
            "--train",$train,"--test",$test,"--pred_dir",$out,
            "--epochs","5","--n_exp","5","--threads","4")
  "[start] $name" | Out-File -Append -FilePath "$out\console_fix.log" -Encoding utf8
  & $py @args *>> "$out\logs_$name.log"
  "[done] $name" | Out-File -Append -FilePath "$out\console_fix.log" -Encoding utf8
}
