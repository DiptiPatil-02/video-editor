import React, { useEffect } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { LayoutDashboard, Upload, Play, History, Settings, Video } from 'lucide-react';
import { motion } from 'framer-motion';

const Sidebar = () => {
  const location = useLocation();

  // Auto-clean stale job entries on mount so the nav link is always accurate
  useEffect(() => {
    const saved = localStorage.getItem('activeJob');
    if (saved) {
      try {
        const { status } = JSON.parse(saved);
        if (status !== 'processing') localStorage.removeItem('activeJob');
      } catch { localStorage.removeItem('activeJob'); }
    }
  }, []);

  const activeJob = JSON.parse(localStorage.getItem('activeJob') || '{}');
  const activePath = (activeJob.jobId && activeJob.status === 'processing')
    ? `/processing?jobId=${activeJob.jobId}`
    : '/processing';

  const menuItems = [
    { icon: LayoutDashboard, label: 'Dashboard', path: '/' },
    { icon: Upload, label: 'Upload Videos', path: '/upload' },
    { icon: Play, label: 'Current Process', path: activePath },
    { icon: History, label: 'History', path: '/history' },
  ];

  return (
    <aside className="w-64 bg-slate-900 border-r border-slate-800 flex flex-col">
      <div className="p-6 flex items-center gap-3">
        <div className="w-8 h-8 bg-indigo-600 rounded-lg flex items-center justify-center">
          <Video className="w-5 h-5 text-white" />
        </div>
        <span className="font-bold text-xl tracking-tight">AI Editor</span>
      </div>

      <nav className="flex-1 px-4 py-4 space-y-2">
        {menuItems.map((item) => {
          const isActive = location.pathname === item.path;
          return (
            <Link
              key={item.path}
              to={item.path}
              className={`flex items-center gap-3 px-4 py-3 rounded-xl transition-all duration-200 group ${
                isActive 
                  ? 'bg-indigo-600/10 text-indigo-500 shadow-sm' 
                  : 'text-slate-400 hover:bg-slate-800 hover:text-slate-200'
              }`}
            >
              <item.icon className="w-5 h-5" />
              <span className="font-medium text-sm">{item.label}</span>
              {isActive && (
                <motion.div
                  layoutId="active-pill"
                  className="ml-auto w-1.5 h-1.5 bg-indigo-500 rounded-full"
                />
              )}
            </Link>
          );
        })}
      </nav>

      <div className="p-6 border-t border-slate-800">
        <div className="bg-slate-800/50 p-4 rounded-xl">
          <p className="text-xs text-slate-500 mb-1">PRO PLAN</p>
          <div className="flex justify-between items-center">
            <span className="text-xs font-semibold text-slate-300">Unlimited Exports</span>
            <span className="text-[10px] bg-green-500/20 text-green-400 px-1.5 py-0.5 rounded leading-none">ACTIVE</span>
          </div>
        </div>
      </div>
    </aside>
  );
};

export default Sidebar;
