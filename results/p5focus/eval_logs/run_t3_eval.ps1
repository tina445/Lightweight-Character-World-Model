# P5-T3 val evaluation runner (Claude worker, 2026-12-18). Each step's stdout/stderr and exit code are kept.
$ErrorActionPreference = 'Continue'
$repo = 'C:\Users\user\Projects\Lightweight Character World Model'
Set-Location $repo
$PY = 'C:/Users/user/miniforge3/envs/lcwm/python.exe'
$env:OMP_NUM_THREADS = '2'
$env:MKL_NUM_THREADS = '2'
$logs = Join-Path $repo 'results\p5focus\eval_logs'
New-Item -ItemType Directory -Force $logs | Out-Null
$status = Join-Path $logs 'steps.tsv'
function Invoke-Step([string]$name, [string[]]$argv) {
    $t0 = Get-Date
    $so = Join-Path $logs "$name.out.log"; $se = Join-Path $logs "$name.err.log"
    if (Test-Path $so) { Add-Content $status "$name`tSKIP_EXISTS`t$($t0.ToString('s'))"; return $false }
    $p = Start-Process -FilePath $PY -ArgumentList $argv -NoNewWindow -Wait -PassThru -RedirectStandardOutput $so -RedirectStandardError $se
    $t1 = Get-Date
    Add-Content $status ("{0}`t{1}`t{2}`t{3}`t{4:N1}s`t{5}" -f $name, $p.ExitCode, $t0.ToString('s'), $t1.ToString('s'), ($t1 - $t0).TotalSeconds, ($argv -join ' '))
    return ($p.ExitCode -eq 0)
}
Add-Content $status "# start $(Get-Date -Format s) OMP=$env:OMP_NUM_THREADS MKL=$env:MKL_NUM_THREADS PY=$PY"
if (-not (Invoke-Step '00_env' @('-c', '"import sys,torch,numpy; print(sys.version); print(torch.__version__, numpy.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else None); print(torch.get_num_threads()); assert torch.get_num_threads()==2"'))) { exit 1 }
Invoke-Step '01_windows' @('python/evaluate.py', 'windows', '--config', 'python/configs/eval_p5_focus_v1.json') | Out-Null
Invoke-Step '02_probes' @('python/evaluate_p5.py', 'probes', '--config', 'python/configs/eval_p5focus_val.json') | Out-Null
Invoke-Step '03_run_e5' @('python/evaluate_p5.py', 'run', '--device', 'cpu', '--config', 'python/configs/eval_p5focus_val.json', '--model', 'p5:checkpoints/p5focus_C_H128h16e5_full_s0/best.pt', '--run-id', 'p5focus_C_H128h16e5_full_s0', '--name', 'C-H128h16-e5') | Out-Null
Invoke-Step '04_run_e21' @('python/evaluate_p5.py', 'run', '--device', 'cpu', '--config', 'python/configs/eval_p5focus_val.json', '--model', 'p5:checkpoints/p5focus_C_H128h16e21_full_s0/best.pt', '--run-id', 'p5focus_C_H128h16e21_full_s0', '--name', 'C-H128h16-e21') | Out-Null
Invoke-Step '05_table' @('python/evaluate_p5.py', 'table', '--config', 'python/configs/eval_p5focus_val.json') | Out-Null
Invoke-Step '06_long_p2val' @('python/p5_long_analysis.py', '--runs', 'p5focus_C_H128h16e5_full_s0', 'p5focus_C_H128h16e21_full_s0', 'p5cap_C_H128h16_full_s0', '--threads', '2', '--out', 'results/p5focus/long_analysis_p2val') | Out-Null
Invoke-Step '07_long_focus' @('python/p5_long_analysis.py', '--dataset', 'p5_focus_v1', '--runs', 'p5focus_C_H128h16e5_full_s0', 'p5focus_C_H128h16e21_full_s0', '--threads', '2', '--out', 'results/p5focus/long_analysis') | Out-Null
Invoke-Step '08_idle_e5' @('python/tools/p5_idle_probe.py', '--checkpoint', 'p5focus_C_H128h16e5_full_s0', '--out', 'results/p5focus/idle_probe/e5') | Out-Null
Invoke-Step '09_idle_e21' @('python/tools/p5_idle_probe.py', '--checkpoint', 'p5focus_C_H128h16e21_full_s0', '--out', 'results/p5focus/idle_probe/e21') | Out-Null
Invoke-Step '10_sit_drift' @('python/tools/p5_sit_drift_analysis.py', '--focus-root', 'checkpoints', '--threads', '2', '--out', 'results/p5focus/sit_drift') | Out-Null
Add-Content $status "# end $(Get-Date -Format s)"
