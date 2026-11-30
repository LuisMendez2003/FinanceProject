// En desarrollo (ng serve en :4200) el backend corre aparte en :8000.
// En producción (Docker/Dokploy) nginx sirve el frontend y redirige /api al backend.
const host = location.hostname === 'localhost' ? '127.0.0.1' : location.hostname;
export const API_URL = location.port === '4200' ? `http://${host}:8000` : '/api';
