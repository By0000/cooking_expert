import type { Device, DeviceStatus, DeviceType } from '../models/device';
import { publishSimulationRefresh } from './simulation/simulationEventBus';

export const deviceStoreKey = 'culinary-master:devices:v1';
export const ROBOT_API_CAPABILITY = 'BtbuCookingDeviceAPI';
export const MIDEA_API_CAPABILITY = 'MideaSteamRoastAPI';
export const DEVICE_TYPE_LABELS: Record<DeviceType, string> = { robot: '烹饪机械臂', steam_roast: '微蒸烤一体机' };
export const deviceStatusLabels: Record<DeviceStatus, string> = {
  online: '在线', offline: '离线', busy: '忙碌', maintenance: '维护中',
};

export function seedDevices(): Device[] {
  return [
    { id: 'device-arm-a', name: 'BTBU烹饪机械臂-01', type: '烹饪机械臂', deviceType: 'robot', status: 'online', capability: ['取料', '翻炒', '装盘', ROBOT_API_CAPABILITY] },
    { id: 'device-oven-a', name: '美的微蒸烤一体机-01', type: '微蒸烤一体机', deviceType: 'steam_roast', status: 'online', capability: ['蒸制', '烘烤', '保温', MIDEA_API_CAPABILITY] },
  ];
}

function isDevice(value: unknown): value is Device {
  if (!value || typeof value !== 'object') return false;
  const device = value as Partial<Device>;
  return typeof device.id === 'string' && Boolean(device.id.trim())
    && typeof device.name === 'string' && Boolean(device.name.trim())
    && typeof device.type === 'string' && Boolean(device.type.trim())
    && (device.deviceType === undefined || device.deviceType === 'robot' || device.deviceType === 'steam_roast')
    && typeof device.status === 'string' && Object.hasOwn(deviceStatusLabels, device.status)
    && Array.isArray(device.capability) && device.capability.every(item => typeof item === 'string' && Boolean(item.trim()));
}

function normalizeDevice(device: Device): Device {
  const deviceType = device.deviceType ?? (device.capability.includes(MIDEA_API_CAPABILITY) || /蒸烤/.test(device.type) ? 'steam_roast' : 'robot');
  const requiredCapability = deviceType === 'robot' ? ROBOT_API_CAPABILITY : MIDEA_API_CAPABILITY;
  const capability = device.capability.includes(requiredCapability) ? device.capability : [...device.capability, requiredCapability];
  return { ...device, deviceType, capability };
}

export function loadDevices(): Device[] {
  if (typeof window === 'undefined') return seedDevices();
  try {
    const raw = window.localStorage.getItem(deviceStoreKey);
    if (raw === null) return seedDevices();
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed) || !parsed.every(isDevice) || new Set(parsed.map(device => device.id)).size !== parsed.length) return seedDevices();
    // An intentionally empty library must stay empty rather than reseeding.
    return parsed.map(normalizeDevice);
  } catch {
    return seedDevices();
  }
}

export function saveDevices(devices: Device[]) {
  if (typeof window !== 'undefined') {
    window.localStorage.setItem(deviceStoreKey, JSON.stringify(devices));
    publishSimulationRefresh();
  }
}

export function deviceFromForm(input: { name: string; type: string; deviceType: DeviceType; status: DeviceStatus; capability: string }, existing?: Device): Device {
  const requiredCapability = input.deviceType === 'robot' ? ROBOT_API_CAPABILITY : MIDEA_API_CAPABILITY;
  const capabilities = input.capability.split(/[,，、\n]/).map(item => item.trim()).filter(Boolean);
  return {
    id: existing?.id ?? `device-${crypto.randomUUID()}`,
    name: input.name.trim(), type: input.type.trim(), deviceType: input.deviceType, status: input.status,
    capability: [...new Set([...capabilities, requiredCapability])],
  };
}

export function loadDevicesByType(deviceType: DeviceType): Device[] { return loadDevices().filter(device => device.deviceType === deviceType); }
export function getDeviceTypeLabel(deviceType: DeviceType): string { return DEVICE_TYPE_LABELS[deviceType] ?? '未知设备类型'; }

export function deviceDispatchIssue(device?: Device): string {
  if (!device) return '暂无可选设备，请先到设备库新增设备。';
  if (device.status !== 'online') return `设备处于${deviceStatusLabels[device.status]}状态，无法开始执行。`;
  const requiredCapability = device.deviceType === 'steam_roast' ? MIDEA_API_CAPABILITY : ROBOT_API_CAPABILITY;
  if (!device.capability.includes(requiredCapability)) return `当前工艺要求 ${requiredCapability} 能力，该设备尚未声明兼容。`;
  return '';
}
