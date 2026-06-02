import React, { useState, useRef } from 'react';
import { Upload as UploadIcon, X, FileVideo, CheckCircle, Terminal, AlertCircle, Play } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import api from '../api/client';
import { useNavigate } from 'react-router-dom';

const Upload = () => {
  const [files, setFiles] = useState([]);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState({});
  const fileInputRef = useRef(null);
  const navigate = useNavigate();

  const handleFileChange = (e) => {
    const selectedFiles = Array.from(e.target.files);
    setFiles((prev) => [...prev, ...selectedFiles.map(file => ({ file, id: Math.random().toString(36).substr(2, 9), status: 'pending' }))]);
  };

  const removeFile = (id) => {
    setFiles((prev) => prev.filter(f => f.id !== id));
  };

  const startUpload = async () => {
    setIsUploading(true);
    // 1. Generate a session-specific projectId for isolation (UUID-compatible)
    const sessionId = crypto.randomUUID();
    
    // Clear previous job data before starting a new one
    localStorage.removeItem('activeJob');
    
    try {
      for (let i = 0; i < files.length; i++) {
        const fileObj = files[i];
        const formData = new FormData();
        formData.append('video', fileObj.file);
        // 2. Pass projectId as query parameter for association
        const uploadUrl = `/upload?projectId=${sessionId}`;

        setFiles(prev => prev.map(f => f.id === fileObj.id ? { ...f, status: 'uploading' } : f));

        await api.post(uploadUrl, formData, {
          onUploadProgress: (progressEvent) => {
            const progress = Math.round((progressEvent.loaded * 100) / progressEvent.total);
            setUploadProgress(prev => ({ ...prev, [fileObj.id]: progress }));
          }
        });

        setFiles(prev => prev.map(f => f.id === fileObj.id ? { ...f, status: 'success' } : f));
      }

      // 3. Trigger generation with the specific projectId
      const genResponse = await api.post('/generate', { projectId: sessionId });
      const jobId = genResponse.data.jobId;
      
      // Save new jobId as the active one
      localStorage.setItem('activeJob', JSON.stringify({ jobId, status: 'processing' }));
      
      navigate(`/processing?jobId=${jobId}`);
    } catch (error) {
      console.error('Upload failed:', error);
      setIsUploading(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-8">
      <div className="text-center">
        <h1 className="text-4xl font-extrabold text-white mb-3">Upload Source Footage</h1>
        <p className="text-slate-400">Select multiple clips. Supported formats: MP4, MOV, AVI, MKV.</p>
      </div>

      <div 
        onClick={() => !isUploading && fileInputRef.current.click()}
        className={`border-2 border-dashed rounded-3xl p-12 transition-all cursor-pointer flex flex-col items-center gap-4 ${
          files.length > 0 ? 'border-indigo-500/50 bg-indigo-500/5' : 'border-slate-800 hover:border-slate-700 bg-slate-900/50'
        }`}
      >
        <input 
          type="file" 
          multiple 
          ref={fileInputRef} 
          onChange={handleFileChange} 
          className="hidden" 
          accept=".mp4,.mov,.avi,.mkv"
        />
        <div className="w-16 h-16 bg-slate-800 rounded-full flex items-center justify-center">
          <UploadIcon className="w-8 h-8 text-slate-400" />
        </div>
        <div className="text-center">
          <p className="text-lg font-semibold text-slate-200">Click or drag & drop</p>
          <p className="text-sm text-slate-500">Up to 500MB per file</p>
        </div>
      </div>

      <AnimatePresence>
        {files.length > 0 && (
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -20 }}
            className="bg-slate-900 border border-slate-800 rounded-3xl overflow-hidden"
          >
            <div className="p-6 border-b border-slate-800 flex justify-between items-center bg-slate-800/20">
              <span className="font-bold text-slate-200">{files.length} Files Selected</span>
              <button 
                onClick={() => setFiles([])}
                className="text-xs text-slate-500 hover:text-slate-300"
              >
                Clear All
              </button>
            </div>
            <div className="max-h-96 overflow-y-auto">
              {files.map((fileObj) => (
                <div key={fileObj.id} className="p-4 flex items-center gap-4 border-b border-slate-800 last:border-0 hover:bg-slate-800/30 transition-colors">
                  <div className="w-10 h-10 bg-slate-800 rounded-lg flex items-center justify-center shrink-0 text-indigo-400">
                    <FileVideo className="w-5 h-5" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex justify-between items-center mb-1">
                      <p className="text-sm font-medium text-slate-200 truncate">{fileObj.file.name}</p>
                      <span className="text-[10px] text-slate-500">{(fileObj.file.size / (1024 * 1024)).toFixed(1)} MB</span>
                    </div>
                    {fileObj.status === 'uploading' && (
                      <div className="w-full bg-slate-800 h-1.5 rounded-full overflow-hidden">
                        <motion.div 
                          className="bg-indigo-500 h-full"
                          initial={{ width: 0 }}
                          animate={{ width: `${uploadProgress[fileObj.id] || 0}%` }}
                        />
                      </div>
                    )}
                  </div>
                  <div className="shrink-0 flex items-center gap-2">
                    {fileObj.status === 'success' ? (
                      <CheckCircle className="w-5 h-5 text-emerald-500" />
                    ) : (
                      !isUploading && (
                        <button onClick={() => removeFile(fileObj.id)} className="p-1 hover:bg-slate-700 rounded text-slate-500 hover:text-rose-500 transition-colors">
                          <X className="w-4 h-4" />
                        </button>
                      )
                    )}
                  </div>
                </div>
              ))}
            </div>
            <div className="p-6 bg-slate-800/10">
              <button
                disabled={isUploading || files.length === 0}
                onClick={startUpload}
                className={`w-full py-4 rounded-2xl font-bold flex items-center justify-center gap-3 transition-all ${
                  isUploading 
                    ? 'bg-slate-800 text-slate-500 cursor-not-allowed' 
                    : 'bg-indigo-600 hover:bg-indigo-500 text-white shadow-xl shadow-indigo-600/20 active:scale-[0.98]'
                }`}
              >
                {isUploading ? (
                  <>
                    <div className="w-5 h-5 border-2 border-slate-500 border-t-transparent rounded-full animate-spin" />
                    Uploading & Preparing...
                  </>
                ) : (
                  <>
                    <Play className="w-5 h-5 fill-current" />
                    Start AI Processing
                  </>
                )}
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="flex items-start gap-4 p-5 bg-slate-900 border border-slate-800 rounded-2xl">
          <div className="p-2 bg-amber-500/10 text-amber-500 rounded-lg">
            <Terminal className="w-4 h-4" />
          </div>
          <div>
            <p className="text-xs font-semibold text-slate-300 uppercase mb-1">Upload Note</p>
            <p className="text-sm text-slate-500">Files are uploaded sequentially to ensure maximum stability and data integrity on the backend.</p>
          </div>
        </div>
        <div className="flex items-start gap-4 p-5 bg-slate-900 border border-slate-800 rounded-2xl">
          <div className="p-2 bg-indigo-500/10 text-indigo-500 rounded-lg">
            <AlertCircle className="w-4 h-4" />
          </div>
          <div>
            <p className="text-xs font-semibold text-slate-300 uppercase mb-1">AI Logic</p>
            <p className="text-sm text-slate-500">The highlight selector uses blur detection, object tracking, and motion analysis (8-step pipeline).</p>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Upload;
