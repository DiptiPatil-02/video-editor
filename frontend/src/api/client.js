import axios from 'axios';

const api = axios.create({
  // Empty baseURL — routes through Vite dev server proxy to http://localhost:8001
  // This avoids CORS issues and port conflicts with multiple server processes
  baseURL: '',
});

export default api;
