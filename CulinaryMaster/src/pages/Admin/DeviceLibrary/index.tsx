import { useEffect, useState } from 'react';
import { Cpu, Pencil, Plus, Trash2 } from 'lucide-react';
import type { Device, DeviceStatus, DeviceType } from '../../../models/device';
import { deviceFromForm, deviceStatusLabels, DEVICE_TYPE_LABELS, loadDevices, MIDEA_API_CAPABILITY, ROBOT_API_CAPABILITY, saveDevices } from '../../../services/deviceStore';
import { Badge, Button, Card, Modal, PageHeader, SearchBox } from '../../../components/UI';
import { ConfirmDialog } from '../../../components/ConfirmDialog';
import { useExecutionTasks } from '../../../services/useExecutionTasks';
import { getDeviceTelemetry } from '../../../services/simulation/deviceTelemetry';
import { publishSimulationEvent } from '../../../services/simulation/simulationEventBus';

type DeviceForm = { name: string; type: string; deviceType: DeviceType; status: DeviceStatus; capability: string };
const emptyForm: DeviceForm = { name: '', type: '', deviceType: 'robot', status: 'offline', capability: '' };

export function DeviceLibrary() {
  const [devices, setDevices] = useState(loadDevices);
  const [query, setQuery] = useState('');
  const [editor, setEditor] = useState<{ device?: Device } | null>(null);
  const [form, setForm] = useState<DeviceForm>(emptyForm);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [deleteDialog, setDeleteDialog] = useState<Device | null>(null);
  const tasks = useExecutionTasks();
  const [clock, setClock] = useState(Date.now());
  useEffect(() => { const timer = window.setInterval(() => setClock(Date.now()), 1000); return () => window.clearInterval(timer); }, []);
  const telemetry = getDeviceTelemetry(clock);
  useEffect(() => {
    devices.forEach(device => publishSimulationEvent({
      domain: 'device', type: 'device.runtime', resourceId: device.id, resourceName: device.name,
      phase: telemetry.phase, progress: telemetry.progress,
      message: `${device.name}运行遥测：${telemetry.runtimeLabel}${device.type.includes('蒸烤') ? ` · ${telemetry.temperature}℃` : ''}`,
    }));
  }, [devices, telemetry]);
  const filtered = devices.filter(device => `${device.name} ${device.type} ${deviceStatusLabels[device.status]} ${device.capability.join(' ')}`.toLowerCase().includes(query.trim().toLowerCase()));
  const openEditor = (device?: Device) => {
    setForm(device ? { ...device, capability: device.capability.filter(item => item !== ROBOT_API_CAPABILITY && item !== MIDEA_API_CAPABILITY).join('、') } : { ...emptyForm });
    setError(''); setEditor({ device });
  };
  const persist = (next: Device[]) => {
    try { saveDevices(next); setDevices(next); return true; }
    catch { return false; }
  };
  const save = () => {
    if (!form.name.trim() || !form.type.trim()) { setError('请填写设备名称和设备类型。'); return; }
    const device = deviceFromForm(form, editor?.device);
    if (!device.capability.length) { setError('请至少填写一项设备能力。'); return; }
    const next = editor?.device ? devices.map(item => item.id === device.id ? device : item) : [...devices, device];
    if (!persist(next)) { setError('保存失败，请检查浏览器本地存储权限或空间。'); return; }
    setEditor(null); setNotice('设备已保存，执行页将读取最新设备信息。');
  };
  const remove = (device: Device) => setDeleteDialog(device);
  const confirmRemove = () => {
    if (!deleteDialog) return;
    setNotice(persist(devices.filter(item => item.id !== deleteDialog.id)) ? '设备已删除。' : '删除失败，请检查浏览器本地存储权限或空间。');
    setDeleteDialog(null);
  };

  return <>
    <PageHeader eyebrow="DEVICE LIBRARY / 03" title="设备库" description="维护设备名称、类型、状态和能力；数据仅保存于当前浏览器，不连接真实设备。" action={<Button icon={Plus} onClick={() => openEditor()}>新增设备</Button>} />
    <div className="recipe-library-toolbar"><div><strong>设备资产 · {devices.length} 台</strong><span>在线 {devices.filter(device => device.status === 'online').length} 台（手动设置的状态）</span></div><SearchBox value={query} onChange={setQuery} placeholder="搜索名称、类型或能力" /></div>
    <div className="device-monitor"><div><span className="status-dot success" /><strong>{devices.filter(device => device.status === 'online').length}</strong><span>在线设备</span></div><div><span className="status-dot warning" /><strong>{devices.filter(device => device.status === 'busy').length}</strong><span>忙碌设备</span></div><div><span className="status-dot" /><strong>{devices.filter(device => device.status === 'maintenance').length}</strong><span>维护设备</span></div><div><span className="status-dot" /><strong>{new Set(devices.flatMap(device => device.capability)).size}</strong><span>能力标识</span></div></div>
    <p className="device-library-note">状态为登记配置，不代表真实连通性。当前样本执行文件需声明 {ROBOT_API_CAPABILITY} 能力；其他设备仍可登记管理。</p>
    {notice && <div className="recipe-library-notice" role="status">{notice}</div>}
    <div className="device-library-grid">{filtered.map(device => <Card key={device.id} className="device-library-card">
      <div className="device-library-heading"><span className="device-library-icon"><Cpu size={23} /></span><div><h2>{device.name}</h2><span>{device.type} · {DEVICE_TYPE_LABELS[device.deviceType]}</span></div><Badge tone={device.status === 'online' ? 'success' : device.status === 'offline' ? 'neutral' : 'warning'}>{deviceStatusLabels[device.status]}</Badge></div>
      <div className="device-runtime-state"><i className={`device-runtime-indicator ${telemetry.phase}`} />运行状态：<strong>{(() => { const task = tasks.find(item => item.deviceId === device.id && item.status === 'running'); if (task) return task.completedSteps === 0 ? '准备' : '执行中'; const recent = tasks.find(item => item.deviceId === device.id && item.status === 'completed' && clock - Date.parse(item.updatedAt) < 10000); return recent ? '完成' : device.status === 'online' ? telemetry.runtimeLabel : '等待'; })()}</strong>{device.type.includes('蒸烤') && <span className="device-runtime-temperature">温度 {(() => { const task = tasks.find(item => item.deviceId === device.id && item.status === 'running'); return task ? `${25 + Math.min(135, task.completedSteps * 35)}℃` : `${telemetry.temperature}℃`; })()}</span>}<small>运行遥测，不覆盖登记状态</small></div>
      <div className="device-library-capabilities"><span>设备能力</span><div>{device.capability.map(capability => <Badge key={capability} tone={capability === ROBOT_API_CAPABILITY ? 'blue' : 'neutral'}>{capability}</Badge>)}</div></div>
      <small className="device-library-id">{device.id}</small>
      <div className="device-library-actions"><Button variant="secondary" icon={Pencil} onClick={() => openEditor(device)}>编辑</Button><Button variant="danger" icon={Trash2} onClick={() => remove(device)}>删除</Button></div>
    </Card>)}</div>
    {!filtered.length && <Card className="recipe-library-empty"><Cpu size={24} /><strong>{devices.length ? '暂无匹配设备' : '设备库为空'}</strong><span>{devices.length ? '请调整搜索条件' : '新增设备后即可在工艺执行页选择'}</span></Card>}
    {editor && <Modal title={editor.device ? '编辑设备' : '新增设备'} onClose={() => setEditor(null)} footer={<><Button variant="secondary" onClick={() => setEditor(null)}>取消</Button><Button onClick={save}>保存设备</Button></>}>
      <div className="recipe-editor-form device-editor-form">
        <label>设备名称<input value={form.name} maxLength={80} onChange={event => setForm({ ...form, name: event.target.value })} placeholder="例如：机械臂B" /></label>
        <label>设备类型<input value={form.type} maxLength={80} onChange={event => setForm({ ...form, type: event.target.value })} placeholder="例如：烹饪机械臂、微蒸烤一体机" /></label>
        <label>设备类别<select value={form.deviceType} onChange={event => setForm({ ...form, deviceType: event.target.value as DeviceType })}>{Object.entries(DEVICE_TYPE_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
        <label>设备状态<select value={form.status} onChange={event => setForm({ ...form, status: event.target.value as DeviceStatus })}>{Object.entries(deviceStatusLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
        <label>设备能力<small>设备接口能力会按类别自动加入；其他能力以逗号、顿号或换行分隔。</small><textarea rows={4} value={form.capability} onChange={event => setForm({ ...form, capability: event.target.value })} placeholder={form.deviceType === 'robot' ? '取料、翻炒、装盘' : '蒸制、烘烤、保温'} /></label>
        {error && <p className="device-editor-error" role="alert">{error}</p>}
      </div>
    </Modal>}
    <ConfirmDialog open={Boolean(deleteDialog)} title="删除设备" message={deleteDialog ? `确认删除设备“${deleteDialog.name}”？已创建任务的历史快照会保留。` : ''} confirmText="删除" onConfirm={confirmRemove} onCancel={() => setDeleteDialog(null)} variant="danger" />
  </>;
}
