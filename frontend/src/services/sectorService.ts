// 板块数据服务
import api from './api';

export interface Sector {
  sector_code: string;
  sector_name: string;
  sector_type: string | null;
}

export const sectorService = {
  async getSectors(sectorType?: string): Promise<Sector[]> {
    const params = new URLSearchParams();
    if (sectorType) params.set('sector_type', sectorType);
    const qs = params.toString();
    const response = await api.get<{ sectors: Sector[]; total: number }>(
      `/sectors${qs ? `?${qs}` : ''}`
    );
    return response.data.sectors;
  },
};
