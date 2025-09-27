import axios from 'axios';

const instance = axios.create({
  baseURL: 'http://localhost:8000', // 后端 API 基础路径
  timeout: 5000,
});

export default instance;
