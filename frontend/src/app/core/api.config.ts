// Si abres la app desde otro dispositivo (por IP), el backend se busca en el mismo equipo.
const host = location.hostname === 'localhost' ? '127.0.0.1' : location.hostname;
export const API_URL = `http://${host}:8000`;