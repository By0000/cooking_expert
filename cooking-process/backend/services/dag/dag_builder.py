from typing import List, Dict, Any
import networkx as nx
import json
import graphviz
import os

class DAGBuilder:
    def __init__(self):
        self.node_types = {
            'ToolAct': {'color': '#FF6B6B', 'shape': 'diamond'},
            'Tool': {'color': '#4ECDC4', 'shape': 'square'},
            'Cond': {'color': '#45B7D1', 'shape': 'circle'},
            'Food': {'color': '#96CEB4', 'shape': 'circle'},
            'State': {'color': '#FFEAA7', 'shape': 'ellipse'},
            'ChefAct': {'color': '#DDA0DD', 'shape': 'rectangle'},
            'Quant': {'color': '#98D8C8', 'shape': 'parallelogram'},
            'Dur': {'color': '#F7DC6F', 'shape': 'parallelogram'},
            'Temp': {'color': '#85C1E2', 'shape': 'parallelogram'},
            'Appr': {'color': '#F8B739', 'shape': 'hexagon'}
        }

        self.edge_types = {
            'Seq': {'color': '#34495E', 'style': 'solid', 'arrow': 'true'},
            'Cond': {'color': '#E74C3C', 'style': 'dashed', 'arrow': 'true'},
            'Use': {'color': '#3498DB', 'style': 'solid', 'arrow': 'true'},
            'Attr': {'color': '#9B59B6', 'style': 'solid', 'arrow': 'true'},
            'Handle': {'color': '#27AE60', 'style': 'solid', 'arrow': 'true'},
            'Gen': {'color': '#F39C12', 'style': 'solid', 'arrow': 'true'}
        }

    def build_dag(self, entities: List[Dict], relationships: List[Dict]) -> Dict[str, Any]:
        """
        Build DAG structure from entities and relationships
        For head nodes (nodes with in-degree 0) that have multiple outgoing edges,
        create separate node instances for each branch to avoid edge crossing and confusion.
        """
        # Create directed graph
        G = nx.DiGraph()

        # First, add all nodes
        for entity in entities:
            node_id = f"node_{entity['id']}"
            node_config = self.node_types.get(entity['type'], {'color': '#95A5A6', 'shape': 'circle'})

            G.add_node(node_id,
                      id=entity['id'],
                      type=entity['type'],
                      text=entity['text'],
                      step=entity.get('step', 0),
                      color=node_config['color'],
                      shape=node_config['shape'],
                      label=f"{entity['type']}: {entity['text']}",
                      original_id=entity['id'])  # Keep track of original entity ID

        # Add edges
        for rel in relationships:
            from_node = f"node_{rel['from']}"
            to_node = f"node_{rel['to']}"
            edge_config = self.edge_types.get(rel['type'], {'color': '#95A5A6', 'style': 'solid', 'arrow': 'true'})

            G.add_edge(from_node, to_node,
                      type=rel['type'],
                      text=rel.get('text', ''),
                      step=rel.get('step', 0),
                      color=edge_config['color'],
                      style=edge_config['style'],
                      arrow=edge_config['arrow'],
                      label=rel['type'])

        # Duplicate head nodes that have multiple outgoing edges
        G = self._duplicate_multi_branch_head_nodes(G)

        # Convert to format suitable for visualization
        dag_data = self._graph_to_vis_format(G)

        # Add additional metadata
        dag_data['metadata'] = {
            'total_nodes': len(entities),
            'total_edges': len(relationships),
            'max_step': max([e.get('step', 0) for e in entities] + [r.get('step', 0) for r in relationships]) if entities or relationships else 0,
            'entity_types': list(set([e['type'] for e in entities])),
            'relationship_types': list(set([r['type'] for r in relationships]))
        }

        return dag_data
    
    def _duplicate_multi_branch_head_nodes(self, G: nx.DiGraph) -> nx.DiGraph:
        """
        Duplicate head nodes (in-degree = 0) that have multiple outgoing edges.
        Each branch gets its own independent node instance.
        
        Exception: Tail nodes (nodes that only appear as end nodes) can be shared.
        """
        # Find head nodes (nodes with in-degree 0)
        head_nodes = [node for node in G.nodes() if G.in_degree(node) == 0]
        
        # Track nodes to duplicate
        nodes_to_duplicate = []
        
        for node in head_nodes:
            out_edges = list(G.out_edges(node))
            # If this head node has multiple outgoing edges, mark it for duplication
            if len(out_edges) > 1:
                nodes_to_duplicate.append((node, out_edges))
        
        # Create new graph with duplicated nodes
        if not nodes_to_duplicate:
            return G  # No duplication needed
        
        # Process each node that needs duplication
        for node, out_edges in nodes_to_duplicate:
            node_data = G.nodes[node]
            
            # Create a copy of the node for each outgoing edge (except the first one)
            for idx, (from_node, to_node) in enumerate(out_edges):
                if idx == 0:
                    # Keep the first edge as is
                    continue
                
                # Create a new node ID for this branch
                new_node_id = f"{node}_branch_{idx}"
                
                # Add the duplicated node with the same attributes
                G.add_node(new_node_id, **node_data)
                
                # Get the edge data
                edge_data = G.edges[from_node, to_node]
                
                # Remove the old edge
                G.remove_edge(from_node, to_node)
                
                # Add new edge from the duplicated node
                G.add_edge(new_node_id, to_node, **edge_data)
        
        return G

    def _graph_to_vis_format(self, G: nx.DiGraph) -> Dict[str, Any]:
        """
        Convert NetworkX graph to visualization format
        """
        nodes = []
        edges = []

        # Convert nodes
        for node_id, node_data in G.nodes(data=True):
            nodes.append({
                'id': node_id,
                'data': {
                    'id': node_data['id'],
                    'type': node_data['type'],
                    'text': node_data['text'],
                    'step': node_data['step'],
                    'label': node_data['label']
                },
                'position': self._calculate_node_position(node_data, len(G.nodes())),
                'style': {
                    'background': node_data['color'],
                    'shape': node_data['shape']
                }
            })

        # Convert edges
        for from_node, to_node, edge_data in G.edges(data=True):
            edges.append({
                'id': f"edge_{from_node}_{to_node}",
                'source': from_node,
                'target': to_node,
                'data': {
                    'type': edge_data['type'],
                    'text': edge_data['text'],
                    'step': edge_data['step'],
                    'label': edge_data['label']
                },
                'style': {
                    'stroke': edge_data['color'],
                    'strokeDasharray': '5,5' if edge_data['style'] == 'dashed' else 'none',
                    'markerEnd': {
                        'type': 'arrowclosed',
                        'color': edge_data['color']
                    }
                },
                'animated': edge_data['type'] == 'Seq'  # Animate sequence edges
            })

        return {
            'nodes': nodes,
            'edges': edges
        }

    def _calculate_node_position(self, node_data: Dict, total_nodes: int) -> Dict[str, float]:
        """
        Calculate node position based on step and type
        """
        step = node_data.get('step', 0)
        node_type = node_data['type']

        # Simple layout: arrange by step, then by type within step
        type_order = ['Food', 'Cond', 'Tool', 'Quant', 'Dur', 'Temp', 'Appr', 'ChefAct', 'ToolAct', 'State']
        type_index = type_order.index(node_type) if node_type in type_order else len(type_order)

        # Calculate position
        x = step * 200  # Horizontal spacing based on step
        y = type_index * 80  # Vertical spacing based on type

        # Add some randomness to avoid exact alignment
        import random
        x += random.uniform(-20, 20)
        y += random.uniform(-10, 10)

        return {'x': x, 'y': y}

  
    def visualize_and_save_dag(self, entities: List[Dict], relationships: List[Dict],
                              output_path: str = "dag_visualization",
                              engine: str = "dot") -> str:
        """
        Visualize the DAG using graphviz and save as PNG image

        Args:
            entities: List of entity dictionaries
            relationships: List of relationship dictionaries
            output_path: Base name for output file (without extension)
            engine: Graphviz layout engine (dot, neato, fdp, sfdp, twopi, circo)

        Returns:
            str: Path to the generated PNG file
        """
        # First, build a NetworkX graph to apply head node duplication logic
        G = nx.DiGraph()
        
        # Add nodes to NetworkX graph
        entity_map = {}  # Map entity IDs to entity data
        for entity in entities:
            node_id = str(entity['id'])
            entity_map[node_id] = entity
            G.add_node(node_id, **entity)
        
        # Add edges to NetworkX graph
        for rel in relationships:
            from_node = str(rel['from'])
            to_node = str(rel['to'])
            G.add_edge(from_node, to_node, **rel)
        
        # Apply head node duplication for multi-branch scenarios
        G = self._duplicate_multi_branch_head_nodes_for_viz(G)
        
        # Now create graphviz visualization with the processed graph
        dot = graphviz.Digraph(comment='Recipe DAG', engine=engine, encoding='utf-8')

        # High resolution settings
        dot.attr(rankdir='TB', size='16,20')  # TB = Top to Bottom, larger size for better quality
        dot.attr(dpi='300')  # High DPI for better image quality
        dot.attr(nodesep='0.8')  # Increase spacing between nodes
        dot.attr(ranksep='1.2')  # Increase spacing between ranks (steps)
        dot.attr(fontsize='16')  # Larger default font size
        dot.attr(margin='0.5')  # Add margin for better spacing

        # Set fonts with better Chinese character support
        font = self._get_chinese_font()
        # Increase font sizes for better readability
        dot.attr('node', fontname=font, fontsize='14', fontcolor='black')
        dot.attr('edge', fontname=font, fontsize='11', fontcolor='black')
        dot.attr('graph', fontname=font, fontsize='16', fontcolor='black')

        # Add all nodes without step grouping (natural layout)
        for node_id, node_data in G.nodes(data=True):
            node_type = node_data.get('type', 'Unknown')
            node_config = self.node_types.get(node_type, {'color': '#95A5A6', 'shape': 'ellipse'})

            # Create label with type and text
            text = node_data.get('text', '').replace('"', '\\"')
            label = f"{node_type}\\n{text}"

            # Convert hex colors to RGB for graphviz
            color = self._hex_to_rgb(node_data.get('color', node_config['color']))

            dot.node(node_id,
                    label=label,
                    shape=node_config['shape'],
                    style='filled,rounded',  # Add rounded corners for better appearance
                    fillcolor=color,
                    color='black',
                    penwidth='2.0',
                    fontname=font,
                    fontsize='14',
                    fontcolor='black')

        # Add edges with styling (using processed graph edges)
        for from_node, to_node, edge_data in G.edges(data=True):
            edge_type = edge_data.get('type', 'Unknown')
            edge_config = self.edge_types.get(edge_type, {'color': '#95A5A6', 'style': 'solid'})

            # Convert hex colors to RGB for graphviz
            color = self._hex_to_rgb(edge_config['color'])

            # Set edge style
            if edge_config['style'] == 'dashed':
                style = 'dashed'
            else:
                style = 'solid'

            # Create edge label - ensure proper escaping
            edge_text = edge_data.get('text', edge_type).replace('"', '\\"')  # Escape quotes
            edge_label = edge_text

            dot.edge(from_node, to_node,
                    label=edge_label,
                    color=color,
                    style=style,
                    penwidth='2.0',
                    fontsize='11',
                    fontcolor='black',
                    fontname=font,
                    arrowsize='1.2')

        # Ensure output directory exists
        output_dir = os.path.dirname(output_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)

        # Render and save
        try:
            # Set environment variables for high DPI rendering
            os.environ['GRAPHVIZ_DOT_DPI'] = '300'

            # Render to high-quality PNG
            output_file = dot.render(output_path, format='png', cleanup=True)
            print(f"High-quality DAG visualization saved to: {output_file}")
            return output_file
        except Exception as e:
            print(f"Error saving DAG visualization: {str(e)}")
            # Try alternative engine if first one fails
            if engine != 'dot':
                print(f"Trying with 'dot' engine instead...")
                return self.visualize_and_save_dag(entities, relationships, output_path, 'dot')
            else:
                raise e

    def _get_chinese_font(self) -> str:
        """
        Get appropriate font for Chinese characters based on platform
        """
        import platform

        system = platform.system().lower()

        if system == 'windows':
            # Windows fonts that support Chinese
            fonts = [
                'Microsoft YaHei',
                'SimHei',
                'SimSun',
                'KaiTi',
                'FangSong',
                'Arial Unicode MS'
            ]
        elif system == 'darwin':  # macOS
            fonts = [
                'PingFang SC',
                'Hiragino Sans GB',
                'STHeiti',
                'Arial Unicode MS',
                'Helvetica'
            ]
        else:  # Linux and others
            fonts = [
                'Noto Sans CJK SC',
                'WenQuanYi Micro Hei',
                'Source Han Sans CN',
                'DejaVu Sans',
                'Liberation Sans'
            ]

        # Try to find an available font
        for font in fonts:
            try:
                # Simple test - if we can create the graph with this font
                test_dot = graphviz.Digraph()
                test_dot.attr('node', fontname=font)
                return font
            except:
                continue

        # Fallback to default
        return 'Arial'

    def _duplicate_multi_branch_head_nodes_for_viz(self, G: nx.DiGraph) -> nx.DiGraph:
        """
        Duplicate head nodes (in-degree = 0) that have multiple outgoing edges.
        This version is for visualization, working with entity-formatted node data.
        """
        # Find head nodes (nodes with in-degree 0)
        head_nodes = [node for node in G.nodes() if G.in_degree(node) == 0]
        
        # Track nodes to duplicate
        nodes_to_duplicate = []
        
        for node in head_nodes:
            out_edges = list(G.out_edges(node))
            # If this head node has multiple outgoing edges, mark it for duplication
            if len(out_edges) > 1:
                nodes_to_duplicate.append((node, out_edges))
        
        # Create new graph with duplicated nodes
        if not nodes_to_duplicate:
            return G  # No duplication needed
        
        # Process each node that needs duplication
        for node, out_edges in nodes_to_duplicate:
            node_data = G.nodes[node]
            
            # Create a copy of the node for each outgoing edge (except the first one)
            for idx, (from_node, to_node) in enumerate(out_edges):
                if idx == 0:
                    # Keep the first edge as is
                    continue
                
                # Create a new node ID for this branch
                new_node_id = f"{node}_branch_{idx}"
                
                # Add the duplicated node with the same attributes
                G.add_node(new_node_id, **node_data)
                
                # Get the edge data
                edge_data = G.edges[from_node, to_node]
                
                # Remove the old edge
                G.remove_edge(from_node, to_node)
                
                # Add new edge from the duplicated node
                G.add_edge(new_node_id, to_node, **edge_data)
        
        return G

    def _hex_to_rgb(self, hex_color: str) -> str:
        """
        Convert hex color to RGB format for graphviz
        """
        if hex_color.startswith('#'):
            hex_color = hex_color[1:]

        try:
            # Convert hex to RGB
            r = int(hex_color[0:2], 16)
            g = int(hex_color[2:4], 16)
            b = int(hex_color[4:6], 16)
            return f"#{r:02x}{g:02x}{b:02x}"
        except:
            return "#95A5A6"  # Default gray color if conversion fails