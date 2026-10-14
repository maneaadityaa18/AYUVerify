import { api } from './api';

export interface DetectionBox {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
}

export interface Detection {
  class_id: number;
  class_name: string;
  confidence: number;
  bbox: DetectionBox;
  normalized_bbox: {
    x1: number;
    y1: number;
    x2: number;
    y2: number;
  };
}

export interface PredictionRecord {
  _id: string;
  identificationId: string;
  userId: string;
  imageUrl: string;
  material: {
    id: string;
    name: string;
    scientificName: string;
  };
  confidence: number;
  riskLevel: 'LOW' | 'MEDIUM' | 'HIGH';
  status: string;
  imageQuality: string;
  inference_time_ms: number;
  device: string;
  detections: Detection[];
  createdAt: string;
}

export const predictionService = {
  async predict(imageFile: File) {
    const formData = new FormData();
    formData.append('image', imageFile);

    const response = await api.post('/predictions', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },

  async getHistory(limit: number = 50): Promise<PredictionRecord[]> {
    const response = await api.get('/predictions/history', {
      params: { limit },
    });
    return response.data;
  }
};
