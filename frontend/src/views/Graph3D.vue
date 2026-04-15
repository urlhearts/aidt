<template>
  <div class="graph-container">
    <div class="header">
      <button @click="goBack" class="back-btn">
        <i class="fas fa-arrow-left"></i> 返回编辑器
      </button>
      <h2>3D 拓扑结构</h2>
    </div>
    <div ref="graphContainer" class="graph-canvas"></div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
import { useCanvasStore } from '../stores/canvasStore'
import ForceGraph3D from '3d-force-graph'
import SpriteText from 'three-spritetext'
import { PID_SYMBOLS } from '../utils/symbols'

const router = useRouter()
const store = useCanvasStore()
const graphContainer = ref(null)
let Graph = null

const goBack = () => {
  router.push('/')
}

onMounted(() => {
  if (!graphContainer.value) return

  // Prepare data from store
  const nodes = []
  const links = []
  const linksSet = new Set()
  const nodeIds = new Set()

  // 1. Add Components ONLY as Nodes (exclude text)
  store.elements.forEach(e => {
    if (!e.type || e.type.toLowerCase() === 'text') return // 过滤掉纯文本元素
    
    const typeName = e.type || 'Unknown'
    
    // 归一化分类名称
    let displayName = '未知元器件'
    const t = typeName.toLowerCase()
    if (t.includes('valve')) displayName = '阀门 (Valve)'
    else if (t.includes('pump') || t.includes('compressor') || t.includes('equipment')) displayName = '设备/泵/压缩机 (Pump/Equipment)'
    else if (t.includes('instrument') || t.includes('meter') || t.includes('indicator') || t.includes('sensor')) displayName = '仪表/传感器 (Instrument/Meter)'
    else if (t.includes('tank') || t.includes('vessel') || t.includes('reactor')) displayName = '容器/储罐 (Tank)'
    else if (t.includes('exchanger') || t.includes('heater') || t.includes('cooler')) displayName = '换热器/冷却器 (Exchanger)'
    else if (t.includes('switch') || t.includes('breaker') || t.includes('relay') || t.includes('motor') || t.includes('generator')) displayName = '开关/断路器/电机 (Switch/Motor)'
    else if (t.includes('joint') || t.includes('connector')) displayName = '接头/连接器 (Joint/Connector)'
    else if (t.includes('cable') || t.includes('wire')) displayName = '线缆 (Wire)'
    else if (t.includes('resistance') || t.includes('capacitor') || t.includes('inductor')) displayName = '电子元件 (Resistance)'
    else if (t.includes('control') || t.includes('digital') || t.includes('terminal')) displayName = '控制设备 (Control/Digital)'
    else displayName = PID_SYMBOLS[e.type] ? PID_SYMBOLS[e.type].name : typeName // 如果都未匹配上，兜底使用标准名

    nodes.push({
      id: e.id,
      name: displayName,
      group: typeName, // 用于基于类别自动着色
      val: 20, // 统一大小
      x_orig: e.x,
      y_orig: e.y
    })
    nodeIds.add(e.id)
  })

  // 2. Process Lines strictly as Edges
  // Since a line can connect multiple lines (a network), we need to find the actual component endpoints for each network
  // To do this, we can use a simple graph traversal to find connected components for any given line.
  
  // Build a fast lookup for line connections
  const lineAdjacency = new Map()
  const lineToComponents = new Map()

  store.lines.forEach(l => {
    lineAdjacency.set(l.id, [])
    const connectedComps = []
    if (l.startElementId && nodeIds.has(l.startElementId)) connectedComps.push(l.startElementId)
    if (l.endElementId && nodeIds.has(l.endElementId)) connectedComps.push(l.endElementId)
    lineToComponents.set(l.id, connectedComps)
  })

  store.lines.forEach(l => {
    const neighbors = lineAdjacency.get(l.id)
    if (l.startConnectedLineIds) {
      l.startConnectedLineIds.forEach(nid => {
        if (lineAdjacency.has(nid)) {
          neighbors.push(nid)
          lineAdjacency.get(nid).push(l.id)
        }
      })
    }
    if (l.endConnectedLineIds) {
      l.endConnectedLineIds.forEach(nid => {
        if (lineAdjacency.has(nid)) {
          neighbors.push(nid)
          lineAdjacency.get(nid).push(l.id)
        }
      })
    }
  })

  // Find connected components (networks of lines) and link the actual equipment nodes
  const visitedLines = new Set()
  store.lines.forEach(l => {
    if (visitedLines.has(l.id)) return

    // BFS/DFS to find all connected lines in this network
    const networkLines = []
    const queue = [l.id]
    visitedLines.add(l.id)

    while (queue.length > 0) {
      const current = queue.shift()
      networkLines.push(current)

      const neighbors = lineAdjacency.get(current) || []
      neighbors.forEach(n => {
        if (!visitedLines.has(n)) {
          visitedLines.add(n)
          queue.push(n)
        }
      })
    }

    // Gather all components connected to this line network
    const connectedEquipments = new Set()
    networkLines.forEach(lineId => {
      const comps = lineToComponents.get(lineId) || []
      comps.forEach(c => connectedEquipments.add(c))
    })

    // Create links between all equipments in this network
    const equipArray = Array.from(connectedEquipments)
    for (let i = 0; i < equipArray.length; i++) {
      for (let j = i + 1; j < equipArray.length; j++) {
        const source = equipArray[i]
        const target = equipArray[j]
        const linkId1 = `${source}-${target}`
        const linkId2 = `${target}-${source}`
        if (!linksSet.has(linkId1) && !linksSet.has(linkId2)) {
          links.push({ source, target })
          linksSet.add(linkId1)
          linksSet.add(linkId2)
        }
      }
    }
  })

  const graphData = { nodes, links }

  // Define colors for different component categories
  const categoryColors = {
    'valve': '#4db8ff',       // 蓝色：阀门
    'equipment': '#ff4500',   // 橙色：设备/泵/压缩机
    'instrument': '#ffd700',  // 黄色：仪表/传感器
    'tank': '#32cd32',        // 绿色：容器/储罐
    'exchanger': '#ff1493',   // 深粉：换热器/冷却器
    'electrical': '#9370db',  // 紫色：开关/断路器/电机
    'connector': '#a9a9a9',   // 灰色：接头/连接器
    'wire': '#cd853f',        // 棕色：线缆
    'electronic': '#20b2aa',  // 海蓝：电子元件(电阻/电容)
    'control': '#ff6347',     // 番茄红：控制设备/终端
    'default': '#cccccc'      // 默认：浅灰
  }

  Graph = ForceGraph3D()(graphContainer.value)
    .graphData(graphData)
    .nodeColor(node => {
      // Map category to color based on component type keywords
      const type = (node.group || '').toLowerCase()
      
      if (type.includes('valve')) return categoryColors['valve']
      if (type.includes('pump') || type.includes('compressor') || type.includes('equipment')) return categoryColors['equipment']
      if (type.includes('instrument') || type.includes('meter') || type.includes('indicator') || type.includes('sensor')) return categoryColors['instrument']
      if (type.includes('tank') || type.includes('vessel') || type.includes('reactor')) return categoryColors['tank']
      if (type.includes('exchanger') || type.includes('heater') || type.includes('cooler')) return categoryColors['exchanger']
      if (type.includes('switch') || type.includes('breaker') || type.includes('relay') || type.includes('motor') || type.includes('generator')) return categoryColors['electrical']
      if (type.includes('joint') || type.includes('connector')) return categoryColors['connector']
      if (type.includes('cable') || type.includes('wire')) return categoryColors['wire']
      if (type.includes('resistance') || type.includes('capacitor') || type.includes('inductor')) return categoryColors['electronic']
      if (type.includes('control') || type.includes('digital') || type.includes('terminal')) return categoryColors['control']
      
      return categoryColors['default'] 
    })
    .nodeVal('val')
    .nodeLabel('name')
    .nodeThreeObject(node => {
      const sprite = new SpriteText(node.name)
      sprite.color = '#ffffff'
      sprite.textHeight = 5
      // 设置一点偏移量，避免文字和节点完全重合
      sprite.position.y = 12
      return sprite
    })
    .nodeThreeObjectExtend(true) // 保留默认节点（小球），只在其上追加 SpriteText
    .linkWidth(2)
    .linkColor(() => 'rgba(255,255,255,0.4)')
    .backgroundColor('#121212')
    .nodeOpacity(0.9)
    .onNodeClick(node => {
      // Aim at node from outside it
      const distance = 100;
      const distRatio = 1 + distance/Math.hypot(node.x, node.y, node.z);

      Graph.cameraPosition(
        { x: node.x * distRatio, y: node.y * distRatio, z: node.z * distRatio }, // new position
        node, // lookAt ({ x, y, z })
        3000  // ms transition duration
      );
    });

  // Optional: Sprite text for labels (requires three-spritetext if we want to show text always)
  // For now, hovering shows the label natively in 3d-force-graph
})

onBeforeUnmount(() => {
  if (Graph) {
    // cleanup
    Graph._destructor && Graph._destructor();
  }
})
</script>

<style scoped>
.graph-container {
  width: 100vw;
  height: 100vh;
  display: flex;
  flex-direction: column;
  background-color: #121212;
  color: white;
}

.header {
  height: 50px;
  display: flex;
  align-items: center;
  padding: 0 20px;
  background-color: #1e1e1e;
  border-bottom: 1px solid #333;
}

.back-btn {
  background: transparent;
  border: 1px solid #ff4500;
  color: #ff4500;
  padding: 6px 12px;
  border-radius: 4px;
  cursor: pointer;
  margin-right: 20px;
  display: flex;
  align-items: center;
  gap: 8px;
  transition: all 0.2s;
}

.back-btn:hover {
  background: rgba(255, 69, 0, 0.1);
}

.graph-canvas {
  flex: 1;
  overflow: hidden;
}
</style>
