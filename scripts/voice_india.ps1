# Synthetic speech only, no hardware recording. Store fixtures under ignored tmp on D.
$ErrorActionPreference="Stop"
if((Get-Location).Drive.Name -ne 'D'){throw 'Run this evaluation from the D-drive repository.'}
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Media.SpeechSynthesis.SpeechSynthesizer,Windows.Media.SpeechSynthesis,ContentType=WindowsRuntime]
$null=[Windows.Storage.Streams.DataReader,Windows.Storage.Streams,ContentType=WindowsRuntime]
$asTask=[System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq "AsTask" -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation' + [char]96 + '1'
} | Select-Object -First 1
function Receive-VoiceResult($operation,[Type]$resultType){
    $task=$asTask.MakeGenericMethod($resultType).Invoke($null,@($operation))
    $task.GetAwaiter().GetResult()
}
$questions=Get-Content -LiteralPath tests/voice_prompts.json -Raw -Encoding UTF8 | ConvertFrom-Json
$out=New-Item -ItemType Directory -Path tmp/india-voice -Force
$synth=[Windows.Media.SpeechSynthesis.SpeechSynthesizer]::new()
try{
    $count=0
    foreach($voice in [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | Where-Object Language -eq 'en-IN'){
        $synth.Voice=$voice
        for($i=1;$i -le $questions.Count;$i++){
            if($i -ge 21 -and $i -le 30){continue}
            $stream=Receive-VoiceResult ($synth.SynthesizeTextToStreamAsync($questions[$i-1])) ([Windows.Media.SpeechSynthesis.SpeechSynthesisStream])
            $reader=[Windows.Storage.Streams.DataReader]::new($stream.GetInputStreamAt(0))
            try{
                $bytes=[byte[]]::new($stream.Size)
                $null=Receive-VoiceResult ($reader.LoadAsync($stream.Size)) ([UInt32])
                $reader.ReadBytes($bytes)
                [IO.File]::WriteAllBytes((Join-Path $out.FullName "$count-$i.wav"),$bytes)
            }finally{$reader.Dispose();$stream.Dispose()}
        }
        $count++
        Write-Output "Generated synthetic source $count"
    }
    if(!$count){throw 'No local en-IN voices installed.'}
}finally{$synth.Dispose()}
