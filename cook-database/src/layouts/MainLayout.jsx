import React, { useState } from 'react';
import { Button, Layout, Menu, Tag } from 'antd';
import { ApartmentOutlined, BookOutlined, DatabaseOutlined, DeleteOutlined, DeploymentUnitOutlined, MenuFoldOutlined, MenuUnfoldOutlined, PieChartOutlined, ReadOutlined } from '@ant-design/icons';

export const navigation = [
  ['dashboard', '数据总览', <PieChartOutlined/>], ['raw', '原始菜谱管理', <BookOutlined/>], ['refined', '精细化菜谱管理', <ReadOutlined/>], ['process', '标准工艺管理', <ApartmentOutlined/>], ['device', '设备工艺管理', <DeploymentUnitOutlined/>], ['graphs', '知识图谱管理', <DatabaseOutlined/>], ['recycle', '回收站与版本管理', <DeleteOutlined/>],
];
export default function MainLayout({ page, onNavigate, connected, children }) {
  const [collapsed, setCollapsed] = useState(false);
  return <Layout className="application"><Layout.Sider width={244} collapsedWidth={76} collapsed={collapsed} breakpoint="lg" onBreakpoint={setCollapsed} className="sidebar">
    <div className="brand"><span className="brand-symbol"><DatabaseOutlined/></span>{!collapsed && <div><b className="brand-name">烹饪知识库管理系统</b><small>知识资产 · 数据管理</small></div>}</div>
    {!collapsed && <div className="nav-caption">知识资产工作台</div>}
    <Menu theme="dark" mode="inline" selectedKeys={[page]} items={navigation.map(([key, label, icon]) => ({ key, label, icon }))} onClick={({ key }) => onNavigate(key)}/>
    {!collapsed && <div className="sidebar-foot"><span className="connection-dot"/>统一业务数据源<small>SQLite 注册表 · JSON 资产<br/>版本与来源可追溯</small></div>}
  </Layout.Sider><Layout className="workspace"><Layout.Header className="topbar"><div><Button type="text" aria-label="折叠导航" onClick={() => setCollapsed(!collapsed)} icon={collapsed ? <MenuUnfoldOutlined/> : <MenuFoldOutlined/>}/><span className="header-path">工作台 <span>/</span> {navigation.find(x => x[0] === page)?.[1]}</span></div><div className="header-right"><Tag color={connected ? 'cyan' : 'default'}>{connected ? '后端已连接' : '后端未连接'}</Tag><span className="avatar">知</span><span>本地管理</span></div></Layout.Header>
    <Layout.Content className="content">{children}<footer className="app-footer">烹饪知识库管理系统 <span>共享数据，独立工作台</span></footer></Layout.Content>
  </Layout></Layout>;
}
