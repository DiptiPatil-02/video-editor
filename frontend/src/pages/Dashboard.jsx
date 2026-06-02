import React from 'react';
import { useQuery } from '@tanstack/react-query';
import api from '../api/client';
import { Video, Star, Clock, CheckCircle, ArrowRight } from 'lucide-react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';

const Dashboard = () => {
  const { data: stats, isLoading } = useQuery({
    queryKey: ['stats'],
    queryFn: async () => {
      const response = await api.get('/stats');
      return response.data;
    },
    refetchInterval: 10000,
  });

  const cards = [
    { label: 'Total Videos', value: stats?.totalVideos || 0, icon: Video, color: 'text-blue-500' },
    { label: 'Highlights Generated', value: stats?.completed || 0, icon: Star, color: 'text-amber-500' },
    { label: 'Avg AI Quality', value: stats?.avgScore || '0%', icon: CheckCircle, color: 'text-emerald-500' },
  ];

  return (
    <div className="space-y-8">
      <div className="flex justify-between items-end">
        <div>
          <h1 className="text-3xl font-bold text-white mb-2">Welcome Back</h1>
          <p className="text-slate-400">Here's what's happening with your AI video projects.</p>
        </div>
        <Link 
          to="/upload"
          className="bg-indigo-600 hover:bg-indigo-500 text-white px-6 py-3 rounded-xl font-semibold flex items-center gap-2 transition-all shadow-lg shadow-indigo-600/20"
        >
          New Project <ArrowRight className="w-4 h-4" />
        </Link>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {cards.map((card, i) => (
          <motion.div
            key={card.label}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.1 }}
            className="bg-slate-900 border border-slate-800 p-6 rounded-2xl relative overflow-hidden group"
          >
            <div className="flex items-center justify-between relative z-10">
              <div>
                <p className="text-slate-400 text-sm font-medium mb-1">{card.label}</p>
                <p className="text-3xl font-bold text-white">{isLoading ? '...' : card.value}</p>
              </div>
              <div className={`p-3 rounded-xl bg-slate-800 ${card.color}`}>
                <card.icon className="w-6 h-6" />
              </div>
            </div>
            <div className="absolute -bottom-6 -right-6 w-24 h-24 bg-indigo-600/5 rounded-full blur-2xl group-hover:bg-indigo-600/10 transition-colors" />
          </motion.div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        <div className="bg-slate-900 border border-slate-800 rounded-3xl p-8">
          <h3 className="text-xl font-bold text-white mb-6">Recent Activity</h3>
          <div className="space-y-6">
            {[1, 2, 3].map((_, i) => (
              <div key={i} className="flex gap-4">
                <div className="w-12 h-12 bg-slate-800 rounded-xl flex items-center justify-center shrink-0">
                  <Clock className="w-5 h-5 text-slate-500" />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex justify-between items-start mb-1">
                    <p className="text-sm font-semibold text-slate-200 truncate">Highlight Reel #00{4-i}</p>
                    <span className="text-[10px] text-slate-500">2h ago</span>
                  </div>
                  <div className="w-full bg-slate-800 h-1 rounded-full overflow-hidden">
                    <div className="bg-indigo-500 h-full w-[100%]" />
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-indigo-600/10 border border-indigo-500/20 rounded-3xl p-8 flex flex-col justify-center items-center text-center">
          <div className="w-20 h-20 bg-indigo-600 rounded-2xl flex items-center justify-center mb-6 shadow-2xl shadow-indigo-600/40">
            <Video className="w-10 h-10 text-white" />
          </div>
          <h3 className="text-2xl font-bold text-white mb-3">Professional AI Editing</h3>
          <p className="text-slate-400 mb-8 max-w-sm">
            Upload raw footage and let our AI handle the extraction of high-interest segments and rendering.
          </p>
          <button className="text-indigo-400 font-semibold hover:text-indigo-300 transition-colors">
            View Sample Output
          </button>
        </div>
      </div>
    </div>
  );
};

export default Dashboard;
