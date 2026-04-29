# FFmpeg Commands Reference

## 오디오 크로스페이드 병합

```bash
ffmpeg -y -i track1.mp3 -i track2.mp3 \
  -filter_complex \
    "[0:a]aresample=48000[r0];[1:a]aresample=48000[r1]; \
     [r0]afade=t=in:d=3[a0]; \
     [a0][r1]acrossfade=d=4:c1=tri:c2=tri[amix]; \
     [amix]afade=t=out:st=290:d=5[out]" \
  -map "[out]" -c:a aac -b:a 192k output.m4a
```

## 핑퐁 루프 생성

```bash
# Step 1: 핑퐁 (원본 + 역재생)
ffmpeg -y -i clip.mp4 \
  -filter_complex "[0:v]split[fwd][rev];[rev]reverse[reversed];[fwd][reversed]concat=n=2:v=1:a=0[out]" \
  -map "[out]" -an -c:v libx264 -crf 23 pingpong.mp4

# Step 2: 루프 + 업스케일
ffmpeg -y -stream_loop 99 -i pingpong.mp4 \
  -t 1800 -vf "scale=1920:1080:flags=lanczos" \
  -an -c:v libx264 -crf 23 -preset medium \
  -movflags +faststart looped.mp4
```

## 최종 합성 (오디오 + 비디오)

```bash
ffmpeg -y -i looped.mp4 -i playlist.m4a \
  -c:v copy -c:a copy \
  -map 0:v:0 -map 1:a:0 \
  -shortest -movflags +faststart \
  final_output.mp4
```
