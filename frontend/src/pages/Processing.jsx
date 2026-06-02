import React, { useEffect, useState, useRef, useCallback } from 'react';
import { useSearchParams, Link } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { CheckCircle, Loader2, Download, ExternalLink, Play, Video, Cpu, Search, Layers, Scissors, Film, AlertCircle } from 'lucide-react';
import api from '../api/client';

const Processing = () => {
  const [searchParams] = useSearchParams();
  const urlJobId = searchParams.get('jobId');
  const [jobId, setJobId] = useState(null);
  const [status, setStatus] = useState(null); // 'processing' | 'completed' | 'error' | null
  const [stage, setStage] = useState('analyzing'); // backend status mapping
  const [videoUrl, setVideoUrl] = useState(null);
  const [currentStep, setCurrentStep] = useState(0);
  const [isDownloading, setIsDownloading] = useState(false);
  const [videoLoaded, setVideoLoaded] = useState(false);
  const [isLoading, setIsLoading] = useState(true);

  const pollTimerRef = useRef(null);

  const steps = [
    { id: 'uploading', label: 'Processing Uploads', icon: Video },
    { id: 'analyzing', label: 'AI Video Analysis', icon: Cpu },
    { id: 'selecting', label: 'Selecting Highlights', icon: Search },
    { id: 'timeline', label: 'Generating Timeline', icon: Scissors },
    { id: 'rendering', label: 'Rendering Reel', icon: Film },
  ];

  // Map backend status to step index
  const getStepFromStatus = (backendStatus) => {
    switch (backendStatus) {
      case 'analyzing': return 1;
      case 'selecting': return 2;
      case 'timeline': return 3;
      case 'rendering': return 4;
      case 'completed': return 5;
      default: return 0;
    }
  };

  // ── Polling Logic (Recursive setTimeout) ───────────────────────────
  const pollStatus = useCallback(async (id) => {
    if (!id) return;

    try {
      const response = await api.get(`/status/${id}?t=${Date.now()}`);
      const data = response.data;
      const backendStatus = data.status;

      console.log(`[Poll] Job ${id} status: ${backendStatus}`);

      if (backendStatus === 'completed') {
        setStatus('completed');
        setStage('completed');
        setVideoUrl(data.finalVideoUrl);
        setCurrentStep(steps.length - 1);
        localStorage.removeItem('activeJob');
        return; // Stop polling
      }

      if (backendStatus === 'failed' || backendStatus === 'error') {
        setStatus('error');
        localStorage.removeItem('activeJob');
        return; // Stop polling
      }

      // Still processing — update stage and schedule next poll
      setStage(backendStatus || 'analyzing');
      setCurrentStep(getStepFromStatus(backendStatus));
      pollTimerRef.current = setTimeout(() => pollStatus(id), 5000);
    } catch (error) {
      console.error('Status poll error:', error);
      if (error.response?.status === 404) {
        setStatus('error');
        localStorage.removeItem('activeJob');
      } else {
        // Retry anyway for other errors
        pollTimerRef.current = setTimeout(() => pollStatus(id), 6000);
      }
    }
  }, []);

  // ── Initial Job Resolution & Restoration ───────────────────────────
  useEffect(() => {
    const resolveJob = async () => {
      let candidateId = urlJobId;
      if (!candidateId) {
        const saved = localStorage.getItem('activeJob');
        if (saved) {
          try {
            const { jobId: savedId } = JSON.parse(saved);
            candidateId = savedId;
          } catch { localStorage.removeItem('activeJob'); }
        }
      }

      if (!candidateId) {
        setIsLoading(false);
        return;
      }

      try {
        const res = await api.get(`/status/${candidateId}?t=${Date.now()}`);
        const data = res.data;
        const statusVal = data.status;

        if (statusVal === 'completed') {
          setStatus('completed');
          setVideoUrl(data.finalVideoUrl);
          setCurrentStep(steps.length - 1);
          setJobId(candidateId);
          setIsLoading(false);
          localStorage.removeItem('activeJob');
          return;
        }

        if (statusVal === 'failed' || statusVal === 'error' || !statusVal) {
          localStorage.removeItem('activeJob');
          setIsLoading(false);
          return;
        }

        // It's an active job — start polling
        setJobId(candidateId);
        setStatus('processing');
        setStage(statusVal);
        setCurrentStep(getStepFromStatus(statusVal));
        setIsLoading(false);
        localStorage.setItem('activeJob', JSON.stringify({ jobId: candidateId, status: 'processing' }));
        pollStatus(candidateId);
      } catch (err) {
        console.error('Initial validation failed:', err);
        // Retry safety: Don't give up immediately on transient errors
        if (err.response?.status >= 500) {
          console.warn('Backend transient error, retrying in 5s...');
          setTimeout(() => resolveJob(), 5000);
          return;
        }
        setIsLoading(false);
        localStorage.removeItem('activeJob');
      }
    };

    resolveJob();
    return () => {
      if (pollTimerRef.current) clearTimeout(pollTimerRef.current);
    };
  }, [urlJobId, pollStatus]);

  const handleDownload = async () => {
    if (!videoUrl) return;
    setIsDownloading(true);
    try {
      const response = await fetch(videoUrl);
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'AI_Highlight_Reel.mp4';
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (error) {
      console.error('Download failed:', error);
      window.open(videoUrl, '_blank');
    } finally {
      setIsDownloading(false);
    }
  };

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] text-center">
        <div className="relative mb-8">
          <div className="w-24 h-24 border-4 border-indigo-500/20 border-t-indigo-500 rounded-full animate-spin" />
          <div className="absolute inset-0 flex items-center justify-center">
            <Layers className="w-8 h-8 text-indigo-400 animate-pulse" />
          </div>
        </div>
        <h2 className="text-2xl font-bold text-white mb-2">Connecting to Pipeline</h2>
        <p className="text-slate-500 max-w-sm">Synchronizing with the AI processing engine...</p>
      </div>
    );
  }

  if (status === 'error') {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] text-center p-8">
        <div className="w-20 h-20 bg-rose-500/10 text-rose-500 rounded-3xl flex items-center justify-center mb-6">
          <AlertCircle className="w-10 h-10" />
        </div>
        <h2 className="text-2xl font-bold text-white mb-2">Process Interrupted</h2>
        <p className="text-slate-500 mb-8 max-w-sm">The background task encountered an error or the job ID is no longer valid.</p>
        <Link to="/upload" className="bg-rose-600 text-white px-8 py-3 rounded-xl font-bold hover:bg-rose-500 transition-all shadow-xl shadow-rose-900/20">
          Try Again
        </Link>
      </div>
    );
  }

  if (!jobId || !status) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] text-center">
        <div className="w-20 h-20 bg-indigo-500/10 text-indigo-500 rounded-3xl flex items-center justify-center mb-6">
          <Play className="w-10 h-10" />
        </div>
        <h2 className="text-2xl font-bold text-white mb-2">No Active Pipeline</h2>
        <p className="text-slate-500 mb-8 max-w-sm">You don't have any videos being processed right now. Head over to upload to create a new highlight reel.</p>
        <Link to="/upload" className="bg-slate-800 text-slate-200 px-6 py-3 rounded-xl font-semibold hover:bg-slate-700 transition-all">
          Go to Upload
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-5xl mx-auto px-4 py-8">
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-12">
        {/* Left Column: Progress Steps */}
        <div className="lg:col-span-1 space-y-8">
          <div>
            <h1 className="text-3xl font-bold text-white mb-4">Pipeline Status</h1>
            <p className="text-slate-400 text-sm">Real-time update from the AI backend processing engine.</p>
          </div>

          <div className="space-y-4">
            {steps.map((step, idx) => {
              const isCompleted = idx < currentStep || status === 'completed';
              const isCurrent = idx === currentStep && status !== 'completed';

              return (
                <motion.div
                  key={idx}
                  layout
                  initial={{ opacity: 0, x: -20 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: idx * 0.1 }}
                  className={`flex items-center gap-4 p-4 rounded-2xl border transition-all duration-500 ${isCurrent ? 'bg-indigo-600/10 border-indigo-500/30 shadow-[0_0_15px_rgba(79,70,229,0.1)]' :
                    isCompleted ? 'bg-slate-900/80 border-slate-800 opacity-60' : 'bg-slate-900/20 border-slate-900/50 opacity-30'
                    }`}
                >
                  <div className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 transition-colors duration-500 ${isCompleted ? 'bg-emerald-500/20 text-emerald-500' :
                    isCurrent ? 'bg-indigo-600 text-white shadow-lg shadow-indigo-600/20' : 'bg-slate-800 text-slate-500'
                    }`}>
                    {isCompleted ? <CheckCircle className="w-5 h-5" /> :
                      isCurrent ? <Loader2 className="w-5 h-5 animate-spin" /> :
                        <step.icon className="w-5 h-5" />}
                  </div>
                  <div>
                    <p className={`font-semibold text-sm transition-colors duration-500 ${isCurrent ? 'text-indigo-400' : 'text-slate-300'}`}>{step.label}</p>
                    <p className="text-[10px] uppercase tracking-wider text-slate-500 font-bold">
                      {isCompleted ? 'Finished' : isCurrent ? 'In Progress' : 'Pending'}
                    </p>
                  </div>
                </motion.div>
              );
            })}
          </div>
        </div>

        {/* Right Column: Preview & Controls */}
        <div className="lg:col-span-2 space-y-8">
          <div className="bg-slate-900 border border-slate-800 rounded-[2.5rem] overflow-hidden aspect-video relative group shadow-2xl bg-black">
            <AnimatePresence mode="wait">
              {status === 'completed' && videoUrl ? (
                <motion.div
                  key="video"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  className="w-full h-full"
                >
                  <video
                    src={videoUrl}
                    controls
                    className={`w-full h-full object-cover transition-opacity duration-700 ${videoLoaded ? 'opacity-100' : 'opacity-0'}`}
                    autoPlay
                    onLoadedMetadata={() => setVideoLoaded(true)}
                    onCanPlay={() => setVideoLoaded(true)}
                    onError={(e) => {
                      console.error("[DEBUG] Video playback error observed:", e);
                    }}
                  />
                  {!videoLoaded && (
                    <div className="absolute inset-0 flex flex-col items-center justify-center bg-slate-950/80 backdrop-blur-sm">
                      <Loader2 className="w-12 h-12 text-indigo-500 animate-spin mb-4" />
                      <p className="text-white font-bold text-lg">Preparing Live Preview...</p>
                    </div>
                  )}
                </motion.div>
              ) : (
                <motion.div
                  key="loader"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  className="w-full h-full flex flex-col items-center justify-center p-12 text-center"
                >
                  <div className="relative mb-8">
                    <div className="w-32 h-32 border-4 border-indigo-500/20 border-t-indigo-500 rounded-full animate-spin" />
                    <div className="absolute inset-0 flex items-center justify-center">
                      <Cpu className="w-10 h-10 text-indigo-400 animate-pulse" />
                    </div>
                  </div>
                  <h3 className="text-2xl font-bold text-white mb-2">
                    {stage === 'analyzing' ? 'Analyzing your footage...' : stage === 'selecting' ? 'Curating highlights...' : stage === 'timeline' ? 'Generating timeline...' : stage === 'rendering' ? 'Rendering final reel...' : 'AI is processing...'}
                  </h3>
                  <p className="text-slate-500 max-w-xs leading-relaxed">
                    {stage === 'analyzing'
                      ? 'Performing deep vision analysis to find the most cinematic moments.'
                      : stage === 'selecting'
                        ? 'The AI is currently selecting the best segments based on blur, motion, and faces.'
                        : stage === 'timeline'
                          ? 'Assembling selected highlights into a cinematic sequence.'
                          : stage === 'rendering'
                            ? 'FFmpeg is assembling your highlight reel with professional transitions.'
                            : 'Organizing clips and normalizing audio levels for a premium look.'}
                  </p>
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {/* Download Buttons */}
          {status === 'completed' && videoLoaded && (
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              className="flex flex-col md:flex-row gap-4"
            >
              <button
                onClick={handleDownload}
                disabled={isDownloading}
                className="flex-1 bg-white text-slate-950 font-bold py-4 rounded-2xl flex items-center justify-center gap-3 hover:bg-slate-200 transition-all shadow-xl"
              >
                {isDownloading ? <Loader2 className="w-5 h-5 animate-spin" /> : <Download className="w-5 h-5" />}
                {isDownloading ? 'Downloading...' : 'Download Final Video'}
              </button>
              <button
                onClick={() => window.open(videoUrl, '_blank')}
                className="px-8 bg-slate-900 border border-slate-800 text-slate-200 font-bold py-4 rounded-2xl flex items-center justify-center gap-3 hover:bg-slate-800 transition-all"
              >
                <ExternalLink className="w-5 h-5" />
                Open External
              </button>
            </motion.div>
          )}

          {/* Marketing Card */}
          <div className="bg-gradient-to-br from-indigo-600 to-violet-700 border border-indigo-400/30 p-8 rounded-[2.5rem] text-white shadow-xl shadow-indigo-600/10">
            <h4 className="text-xl font-bold mb-2">Pro Engine Optimization</h4>
            <p className="text-indigo-100/70 mb-6 text-sm leading-relaxed">Your video is being processed with 480p resolution analysis and sequential frame reading for maximum efficiency.</p>
            <div className="flex gap-2">
              {[0.1, 0.2, 0.3, 0.4].map((delay, idx) => (
                <div key={idx} className="h-1 flex-1 bg-white/10 rounded-full overflow-hidden">
                  <motion.div
                    initial={{ width: 0 }}
                    animate={{ width: '100%' }}
                    transition={{ duration: 12, repeat: Infinity, delay: delay }}
                    className="h-full bg-white shadow-[0_0_12px_rgba(255,255,255,0.6)]"
                  />
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Processing;

// in frontend it is processing on selecting highlights...............