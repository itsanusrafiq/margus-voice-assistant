# Video with ffmpeg (cookbook)
ffmpeg/ffprobe are installed (winget Gyan.FFmpeg). Always check results with ffprobe. Work on copies; never overwrite the source.

## Inspect
- Duration: `ffprobe -v error -show_entries format=duration -of csv=p=0 "in.mp4"`
- Streams: `ffprobe -v error -show_entries stream=codec_type,codec_name,width,height,r_frame_rate -of compact "in.mp4"`

## Normalize every part before joining (same size, fps, audio)
```
ffmpeg -y -i in.mp4 -vf "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=30,format=yuv420p" ^
  -c:v libx264 -preset medium -crf 20 -c:a aac -b:a 192k -ar 48000 -ac 2 -af loudnorm=I=-14:TP=-1.5:LRA=11 out_norm.mp4
```

## Join (concat) normalized parts
Write list.txt with lines `file 'ep01.mp4'` ... then:
`ffmpeg -y -f concat -safe 0 -i list.txt -c copy joined.mp4`

## Replace audio with a dub track
`ffmpeg -y -i video.mp4 -i dub.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -shortest dubbed.mp4`

## Vertical 9:16 Short from a 16:9 clip (blurred background)
```
ffmpeg -y -ss 00:01:10 -t 45 -i in.mp4 -filter_complex ^
 "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=20:2[bg];[0:v]scale=1080:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,format=yuv420p" ^
 -c:v libx264 -crf 20 -c:a aac -b:a 160k short.mp4
```

## Burn subtitles (SRT) - big captions for Shorts
`ffmpeg -y -i short.mp4 -vf "subtitles=caps.srt:force_style='FontName=Arial,FontSize=14,Bold=1,Outline=2,Alignment=2,MarginV=90'" -c:a copy short_caps.mp4`
(Escape Windows paths in the subtitles filter: `subtitles='C\:/path/caps.srt'`.)

## Background music under voice (ducking)
```
ffmpeg -y -i voice.wav -i music.mp3 -filter_complex ^
 "[1:a]volume=0.25[m];[m][0:a]sidechaincompress=threshold=0.05:ratio=8:attack=20:release=300[duck];[0:a][duck]amix=inputs=2:duration=first" mix.wav
```

## Thumbnail still + text
- Grab a frame: `ffmpeg -y -ss 00:12:03 -i in.mp4 -frames:v 1 -q:v 2 frame.jpg`
- Compose text and layout with Python PIL (big bold font, stroke, 1280x720, <2 MB JPG). Make 2 variants.

## Chapters from durations
Sum ffprobe durations of the ordered parts; format each start as H:MM:SS; first chapter 0:00.

## Verify before saying done
ffprobe the output: duration close to expected, 1 video + 1 audio stream, expected resolution; play 3 points (start/middle/end) by grabbing frames.
