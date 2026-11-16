export type DeviceStatus = 'online' | 'offline' | 'busy' | 'maintenance';
export type DeviceType = 'robot' | 'steam_roast';

export interface Device {
  id: string;
  name: string;
  type: string;
  deviceType: DeviceType;
  capability: string[];
  status: DeviceStatus;
}
