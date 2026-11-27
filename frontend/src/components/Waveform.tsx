import React, { useEffect, useRef } from 'react';

interface WaveformProps {
  analyser: AnalyserNode | null;
  isActive: boolean;
  color?: string;
  height?: number;
}

export const Waveform: React.FC<WaveformProps> = ({
  analyser,
  isActive,
  color = '#1b6348',
  height = 56,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    let animationFrameId: number;
    const bufferLength = analyser ? analyser.frequencyBinCount : 64;
    const dataArray = new Uint8Array(bufferLength);

    const render = () => {
      const width = canvas.width;
      const h = canvas.height;

      ctx.clearRect(0, 0, width, h);

      if (analyser && isActive) {
        analyser.getByteFrequencyData(dataArray);
      } else {
        dataArray.fill(0);
      }

      // Draw subtle background horizontal center line
      ctx.beginPath();
      ctx.strokeStyle = 'rgba(180, 185, 180, 0.25)';
      ctx.lineWidth = 1;
      ctx.moveTo(0, h / 2);
      ctx.lineTo(width, h / 2);
      ctx.stroke();

      // Number of bars across width
      const barCount = 36;
      const barWidth = 4;
      const gap = (width - barCount * barWidth) / (barCount + 1);

      for (let i = 0; i < barCount; i++) {
        const x = gap + i * (barWidth + gap);
        // Sample from low-to-mid speech frequencies
        const dataIndex = Math.floor((i / barCount) * Math.min(bufferLength, 32));
        const rawValue = dataArray[dataIndex] || 0;

        // Base height when idle creates a gentle clinical breathing wave
        const time = Date.now() * 0.003;
        const idlePulse = isActive
          ? 4
          : 2 + Math.sin(time + i * 0.25) * 1.5;

        const dynamicHeight = (rawValue / 255) * (h * 0.78);
        const barHeight = Math.max(idlePulse, dynamicHeight);

        const y = (h - barHeight) / 2;

        ctx.fillStyle = isActive ? color : 'rgba(139, 142, 134, 0.45)';
        ctx.beginPath();
        // Pill-shaped rounded bars
        ctx.roundRect(x, y, barWidth, barHeight, 2);
        ctx.fill();
      }

      animationFrameId = requestAnimationFrame(render);
    };

    render();

    return () => {
      cancelAnimationFrame(animationFrameId);
    };
  }, [analyser, isActive, color, height]);

  return (
    <div className="w-full flex items-center justify-center py-2 px-3 bg-clinic-subtle/50 rounded-xl border border-hairline overflow-hidden">
      <canvas
        ref={canvasRef}
        width={320}
        height={height}
        className="w-full max-w-xs h-14"
      />
    </div>
  );
};
