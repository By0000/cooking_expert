import React from 'react';
import { Empty } from 'antd';
import { pretty } from '../utils/data.js';
export default function JsonViewer({ value }) { return value === undefined ? <Empty description="暂无内容"/> : <pre className="json-viewer">{typeof value === 'string' ? value : pretty(value)}</pre>; }
