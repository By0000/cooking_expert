import type { VideoHTMLAttributes } from 'react';

interface VideoPlayerProps extends Omit<VideoHTMLAttributes<HTMLVideoElement>, 'src' | 'poster' | 'aria-label'> {
  src: string;
  poster?: string;
  title: string;
}

export function VideoPlayer({ src, poster, title, children, ...props }: VideoPlayerProps) {
  return <video src={src} poster={poster} aria-label={title} {...props}>{children ?? '您的浏览器不支持 HTML5 视频播放。'}</video>;
}
