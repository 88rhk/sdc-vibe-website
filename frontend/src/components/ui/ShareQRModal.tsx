import React, { useRef, useState } from 'react';
import { QRCodeCanvas, QRCodeSVG } from 'qrcode.react';
import { Check, Copy, Download, ExternalLink, X } from 'lucide-react';
import { TrackBadge } from './Badges';
import type { SurveySummary } from '../../types';

export function ShareQRModal({
  survey,
  onClose,
}: {
  survey: SurveySummary;
  onClose: () => void;
}) {
  const [copied, setCopied] = useState(false);
  const canvasWrapRef = useRef<HTMLDivElement>(null);
  const svgWrapRef = useRef<HTMLDivElement>(null);

  const shareUrl = `${window.location.origin}/s/${survey.slug}`;

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(shareUrl);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      const inp = document.createElement('input');
      inp.value = shareUrl;
      document.body.appendChild(inp);
      inp.select();
      document.execCommand('copy');
      inp.remove();
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const downloadPNG = () => {
    const canvas = canvasWrapRef.current?.querySelector('canvas');
    if (!canvas) return;
    const url = canvas.toDataURL('image/png');
    const a = document.createElement('a');
    a.href = url;
    a.download = `${survey.slug}-qr.png`;
    a.click();
  };

  const downloadSVG = () => {
    const svg = svgWrapRef.current?.querySelector('svg');
    if (!svg) return;
    const serializer = new XMLSerializer();
    const source = serializer.serializeToString(svg);
    const blob = new Blob([source], { type: 'image/svg+xml;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${survey.slug}-qr.svg`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-4 flex items-start justify-between gap-3">
          <div>
            <h2 className="text-lg font-bold text-slate-900">Share Guest Survey</h2>
            <p className="mt-0.5 text-sm text-slate-500">{survey.title}</p>
            <div className="mt-2 flex items-center gap-2">
              <TrackBadge track={survey.track} />
              <span className="text-xs text-slate-400">{survey.cohort}</span>
            </div>
          </div>
          <button
            onClick={onClose}
            aria-label="Close modal"
            className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-600"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="my-5 flex flex-col items-center justify-center rounded-2xl border border-slate-200 bg-slate-50 p-6">
          <div ref={canvasWrapRef} className="rounded-xl bg-white p-3 shadow-sm">
            <QRCodeCanvas value={shareUrl} size={200} level="H" includeMargin />
          </div>
          <div ref={svgWrapRef} className="hidden">
            <QRCodeSVG value={shareUrl} size={512} level="H" includeMargin />
          </div>
          <p className="mt-3 text-xs text-slate-500">
            Scan to open on mobile — no login required
          </p>
        </div>

        <div className="mb-4">
          <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-500">
            Public Guest Link
          </label>
          <div className="flex gap-2">
            <input type="text" readOnly value={shareUrl} className="input flex-1 bg-slate-50 font-mono text-xs" />
            <button onClick={handleCopy} className="btn-primary shrink-0 px-3.5">
              {copied ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />}
              {copied ? 'Copied' : 'Copy'}
            </button>
          </div>
        </div>

        <div className="grid grid-cols-3 gap-2">
          <button onClick={downloadPNG} className="btn-secondary px-2 py-2 text-xs">
            <Download className="h-3.5 w-3.5" /> PNG
          </button>
          <button onClick={downloadSVG} className="btn-secondary px-2 py-2 text-xs">
            <Download className="h-3.5 w-3.5" /> SVG
          </button>
          <a
            href={shareUrl}
            target="_blank"
            rel="noreferrer"
            className="btn-secondary px-2 py-2 text-xs"
          >
            <ExternalLink className="h-3.5 w-3.5" /> Open
          </a>
        </div>

        {survey.status !== 'active' && (
          <div className="mt-4 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-800">
            This survey is currently <strong>{survey.status}</strong>. Publish it before sharing so guests can submit responses.
          </div>
        )}
      </div>
    </div>
  );
}
