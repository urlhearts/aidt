import { defineStore } from 'pinia'
import { v4 as uuidv4 } from 'uuid'
import { getSymbolKey, PID_SYMBOLS, SYMBOL_GROUPS } from '../utils/symbols'

export const useCanvasStore = defineStore('canvas', {
  state: () => ({
    elements: [],
    lines: [],
    selectedIds: [], // Array of strings
    mode: 'select', // select, line, text
    backgroundImage: null,
    referenceImage: null, // New: Image for the left panel
    referenceImageWidth: 0,
    referenceImageHeight: 0,
    referenceScale: 1.0, // Zoom level for reference image
    backgroundColor: '#ffffff',
    canvasWidth: 2000,
    canvasHeight: 2000,
    canvasScale: 1.0, // Zoom level for canvas
    imageId: null,
    pages: [], // Array of page objects { image_id, image_url, width, height }
    currentPageIndex: 0,
    isDetecting: false,
    clipboard: null, // { type: 'multi', data: [...] }
    history: [{ elements: [], lines: [], selectedIds: [] }],
    historyIndex: 0,
    categoryDefaults: {}, // Map of Group Title -> Symbol Key
    // Path Query State
    pathQueryStartNode: null,
    pathQueryEndNode: null,
    foundPaths: [], // Array of paths
    activePathIndex: -1, // New: Index of the currently highlighted path
    confidenceThreshold: 0.5 // Threshold for confidence filtering (0-1)
  }),
  
  actions: {
    // ... existing actions ...
    toggleNightMode() {
      this.isNightMode = !this.isNightMode
    },

    exportData() {
      // Save current state to pages array if applicable
      if (this.pages && this.pages.length > 0 && this.pages[this.currentPageIndex]) {
        this.pages[this.currentPageIndex].elements = JSON.parse(JSON.stringify(this.elements))
        this.pages[this.currentPageIndex].lines = JSON.parse(JSON.stringify(this.lines))
      }

      // Components: Add ocr_text field explicitly for clarity
      // Ensure rotation is always exported
      const components = this.elements
        .filter(e => e.type !== 'Text')
        .map(e => ({
            ...e,
            rotation: e.rotation !== undefined ? Number(e.rotation) : 0,
            ocr_text: e.text || undefined // Include ocr_text if text exists
        }))
      
      const texts = this.elements
        .filter(e => e.type === 'Text')
        .map(e => ({
            ...e,
            rotation: e.rotation !== undefined ? Number(e.rotation) : 0
        }))

      const perCategory = {}
      components.forEach(c => {
        const key = PID_SYMBOLS[c.type] ? PID_SYMBOLS[c.type].name : c.type
        perCategory[key] = (perCategory[key] || 0) + 1
      })
      const stats = {
        components_total: components.length,
        lines_total: this.lines.length,
        texts_total: texts.length,
        per_category: perCategory
      }

      return JSON.stringify({
        reference: {
          image: this.referenceImage,
          width: this.referenceImageWidth,
          height: this.referenceImageHeight,
          scale: this.referenceScale
        },
        lines: this.lines,
        components: components,
        texts: texts,
        stats: stats,
        categoryDefaults: this.categoryDefaults,
        currentPageIndex: this.currentPageIndex
      }, null, 2)
    },

    importData(jsonString) {
      try {
        const data = JSON.parse(jsonString)
        
        // Basic validation
        if ((!data.elements && !data.components) || !data.lines) {
          throw new Error('Invalid PID file format')
        }

        if (data.pages && data.pages.length > 0) {
           this.pages = data.pages
           this.currentPageIndex = data.currentPageIndex || 0
        } else {
           this.pages = []
           this.currentPageIndex = 0
        }

        // Restore state
        if (data.components || data.texts) {
            this.elements = [
                ...(data.components || []),
                ...(data.texts || [])
            ]
        } else {
            this.elements = data.elements || []
        }
        
        // Ensure data integrity and default values
        this.elements.forEach(el => {
            if (el.rotation === undefined || el.rotation === null || isNaN(Number(el.rotation))) {
                el.rotation = 0
            } else {
                el.rotation = Number(el.rotation)
            }
            
            // Ensure numeric coordinates and dimensions
            el.x = Number(el.x) || 0
            el.y = Number(el.y) || 0
            el.width = Number(el.width) || (PID_SYMBOLS[el.type] ? PID_SYMBOLS[el.type].width : 50)
            el.height = Number(el.height) || (PID_SYMBOLS[el.type] ? PID_SYMBOLS[el.type].height : 50)
        })

        this.lines = data.lines || []
        this.categoryDefaults = data.categoryDefaults || {}
        
        if (data.canvas) {
          this.canvasWidth = data.canvas.width || 2000
          this.canvasHeight = data.canvas.height || 2000
          this.backgroundColor = data.canvas.backgroundColor || '#ffffff'
          // Optional: restore scale or fit to screen? Maybe let user decide.
          // this.canvasScale = data.canvas.scale || 1.0 
        }
        
        if (data.reference) {
          this.referenceImage = data.reference.image
          this.referenceImageWidth = data.reference.width
          this.referenceImageHeight = data.reference.height
          this.referenceScale = data.reference.scale || 1.0
        }

        // Reset session state
        this.selectedIds = []
        this.mode = 'select'
        this.history = [{ elements: JSON.parse(JSON.stringify(this.elements)), lines: JSON.parse(JSON.stringify(this.lines)), selectedIds: [] }]
        this.historyIndex = 0
        
        // Re-bind connections to ensure consistency
        this.bindLinesToElements()
        this.bindLinesToLines()
        
        return true
      } catch (e) {
        console.error('Import failed:', e)
        return false
      }
    },

    setPathQueryStartNode(id) {
      this.pathQueryStartNode = id
      this.pathQueryEndNode = null
      this.foundPaths = []
      this.activePathIndex = -1
    },

    setPathQueryEndNode(id) {
      this.pathQueryEndNode = id
      this.findPaths()
    },

    setPages(pages) {
      this.pages = pages.map(p => ({
        ...p,
        elements: [],
        lines: []
      }))
      this.currentPageIndex = 0
      if (this.pages.length > 0) {
        this.loadPage(0, false)
      }
    },

    setPage(index) {
      if (index >= 0 && index < this.pages.length) {
        // Save current state to current page before switching
        if (this.pages[this.currentPageIndex]) {
          this.pages[this.currentPageIndex].elements = JSON.parse(JSON.stringify(this.elements))
          this.pages[this.currentPageIndex].lines = JSON.parse(JSON.stringify(this.lines))
        }
        this.currentPageIndex = index
        this.loadPage(index, true)
      }
    },

    loadPage(index, restoreState = true) {
      const page = this.pages[index]
      this.imageId = page.image_id
      this.referenceImage = page.image_url
      this.referenceImageWidth = page.width
      this.referenceImageHeight = page.height
      this.canvasWidth = page.width
      this.canvasHeight = page.height
      
      if (restoreState && page.elements) {
        this.elements = JSON.parse(JSON.stringify(page.elements))
        this.lines = JSON.parse(JSON.stringify(page.lines))
      } else {
        this.elements = []
        this.lines = []
      }
      
      this.selectedIds = []
      this.history = [{ elements: JSON.parse(JSON.stringify(this.elements)), lines: JSON.parse(JSON.stringify(this.lines)), selectedIds: [] }]
      this.historyIndex = 0
    },

    resetPathQuery() {
      this.pathQueryStartNode = null
      this.pathQueryEndNode = null
      this.foundPaths = []
      this.activePathIndex = -1
    },
    
    setActivePathIndex(index) {
      this.activePathIndex = index
    },

    findPaths() {
      if (!this.pathQueryStartNode || !this.pathQueryEndNode) return

      const startId = this.pathQueryStartNode
      const endId = this.pathQueryEndNode
      
      // 1. Build Adjacency Graph (Nodes = Elements + Lines)
      // adj[id] = [neighborId, neighborId...]
      const adj = {} 
      const ensureAdj = (id) => { if (!adj[id]) adj[id] = [] }

      this.lines.forEach(l => {
         ensureAdj(l.id)
         
         // Element <-> Line
         if (l.startElementId) {
             ensureAdj(l.startElementId)
             adj[l.startElementId].push(l.id)
             adj[l.id].push(l.startElementId)
         }
         if (l.endElementId) {
             ensureAdj(l.endElementId)
             adj[l.endElementId].push(l.id)
             adj[l.id].push(l.endElementId)
         }
         
         // Line <-> Line
         if (l.startConnectedLineIds) {
             l.startConnectedLineIds.forEach(nid => {
                 ensureAdj(nid)
                 adj[l.id].push(nid)
                 adj[nid].push(l.id)
             })
         }
         if (l.endConnectedLineIds) {
             l.endConnectedLineIds.forEach(nid => {
                 ensureAdj(nid)
                 adj[l.id].push(nid)
                 adj[nid].push(l.id)
             })
         }
      })

      // 2. BFS to find paths (shortest first)
      const results = []
      
      // Build a map for O(1) access to items during BFS
      const itemMap = {}
      this.elements.forEach(e => itemMap[e.id] = e)
      this.lines.forEach(l => itemMap[l.id] = l)
      
      // Helper: Get connection point between two items
      const getContactPoint = (id1, id2) => {
        const item1 = itemMap[id1]
        const item2 = itemMap[id2]
        if (!item1 || !item2) return null
        
        // Case 1: Line and Element
        if (item1.type === 'line' && item2.type !== 'line') {
            if (item1.startElementId === item2.id) return {x: item1.x1, y: item1.y1}
            if (item1.endElementId === item2.id) return {x: item1.x2, y: item1.y2}
            return null 
        }
        if (item1.type !== 'line' && item2.type === 'line') {
            if (item2.startElementId === item1.id) return {x: item2.x1, y: item2.y1}
            if (item2.endElementId === item1.id) return {x: item2.x2, y: item2.y2}
            return null
        }
        
        // Case 2: Line and Line
        if (item1.type === 'line' && item2.type === 'line') {
            const threshold = 4
            // 1. Endpoints
            if (Math.hypot(item1.x1 - item2.x1, item1.y1 - item2.y1) < threshold) return {x: item1.x1, y: item1.y1}
            if (Math.hypot(item1.x1 - item2.x2, item1.y1 - item2.y2) < threshold) return {x: item1.x1, y: item1.y1}
            if (Math.hypot(item1.x2 - item2.x1, item1.y2 - item2.y1) < threshold) return {x: item1.x2, y: item1.y2}
            if (Math.hypot(item1.x2 - item2.x2, item1.y2 - item2.y2) < threshold) return {x: item1.x2, y: item1.y2}
            
            // 2. T-Junctions (Point to Segment)
            const getProj = (px, py, x1, y1, x2, y2) => {
                const l2 = (x2-x1)**2 + (y2-y1)**2
                if (l2===0) return {x:x1, y:y1, d: Math.hypot(px-x1, py-y1)}
                let t = ((px-x1)*(x2-x1) + (py-y1)*(y2-y1)) / l2
                t = Math.max(0, Math.min(1, t))
                const projX = x1 + t*(x2-x1)
                const projY = y1 + t*(y2-y1)
                return {x: projX, y: projY, d: Math.hypot(px-projX, py-projY)}
            }
            
            // Check item1 endpoints on item2
            let p = getProj(item1.x1, item1.y1, item2.x1, item2.y1, item2.x2, item2.y2)
            if (p.d < threshold) return {x: p.x, y: p.y}
            p = getProj(item1.x2, item1.y2, item2.x1, item2.y1, item2.x2, item2.y2)
            if (p.d < threshold) return {x: p.x, y: p.y}
            
            // Check item2 endpoints on item1
            p = getProj(item2.x1, item2.y1, item1.x1, item1.y1, item1.x2, item1.y2)
            if (p.d < threshold) return {x: p.x, y: p.y}
            p = getProj(item2.x2, item2.y2, item1.x1, item1.y1, item1.x2, item1.y2)
            if (p.d < threshold) return {x: p.x, y: p.y}
            
            // 3. Intersection (Cross) - Simplified: if connected but not at endpoints/segments, it must be a cross.
            // Return 'intersection' marker or approximate point?
            // If we return null, we allow the path. That's safe.
            return null
        }
        return null
      }
      
      let iterations = 0;
      const MAX_ITERATIONS = 500000; // Limit iterations to prevent freezing
      const startTime = performance.now();
      const MAX_TIME = 1000; // Limit execution time to 1000ms

      const queue = [{ curr: startId, path: [startId], visited: new Set([startId]) }];

      while (queue.length > 0) {
         iterations++;
         // Safety check for freezing
         if (iterations > MAX_ITERATIONS || (iterations % 500 === 0 && performance.now() - startTime > MAX_TIME)) {
             console.warn('Path finding reached iteration or time limit', iterations);
             break;
         }

         // Limit number of paths found
         if (results.length >= 100) break;
         
         const { curr, path, visited } = queue.shift();
         
         if (curr === endId) {
             results.push(path);
             continue;
         }
         
         // Path length limit (depth)
         if (path.length > 100) continue;
         
         const neighbors = adj[curr] || [];
         const uniqueNeighbors = [...new Set(neighbors)];
         
         const currItem = itemMap[curr];
         const prev = path.length > 1 ? path[path.length - 2] : null;
         const pIn = prev ? getContactPoint(prev, curr) : null;

         for (const next of uniqueNeighbors) {
             if (!visited.has(next)) {
                 // **Pruning Logic**: Avoid "U-turns" or zero-length traversals on lines
                 if (currItem && currItem.type === 'line' && pIn) {
                     const pOut = getContactPoint(next, curr);
                     if (pOut) {
                         const d = Math.hypot(pIn.x - pOut.x, pIn.y - pOut.y);
                         const lineLen = Math.hypot(currItem.x1 - currItem.x2, currItem.y1 - currItem.y2);
                        if (d < 3 && lineLen >= 5) continue;
                     }
                 }
                const nextItem = itemMap[next];
                if (currItem && currItem.type === 'line' && nextItem && nextItem.type === 'line') {
                    const a = [currItem.startElementId, currItem.endElementId].filter(Boolean);
                    const b = [nextItem.startElementId, nextItem.endElementId].filter(Boolean);
                    const shared = a.find(id => b.includes(id));
                    if (shared) continue;
                }
                 
                 const newVisited = new Set(visited);
                 newVisited.add(next);
                 queue.push({ curr: next, path: [...path, next], visited: newVisited });
             }
         }
      }
      
      // Deduplicate paths by their sequence of elements (ignoring lines)
      // This prevents visual clutter when multiple overlapping lines create identical logical paths
      const uniquePaths = []
      const seenSequences = new Set()
      
      // Sort paths by length (simplest first)
      results.sort((a, b) => a.length - b.length)
      
      results.forEach(path => {
          const elemSeq = path.filter(id => {
              const item = itemMap[id]
              return item && item.type !== 'line'
          }).join('|')
          
          if (!seenSequences.has(elemSeq)) {
              seenSequences.add(elemSeq)
              uniquePaths.push(path)
          }
      })
      
      this.foundPaths = uniquePaths
    },
    setCategoryDefault(groupTitle, symbolKey) {
      this.categoryDefaults[groupTitle] = symbolKey
    },
    
    recordSnapshot() {
      // Remove any redo history
      if (this.historyIndex < this.history.length - 1) {
        this.history = this.history.slice(0, this.historyIndex + 1)
      }
      
      const snapshot = {
        elements: JSON.parse(JSON.stringify(this.elements)),
        lines: JSON.parse(JSON.stringify(this.lines)),
        selectedIds: [...this.selectedIds]
      }
      
      this.history.push(snapshot)
      this.historyIndex++
      
      // Limit history size
      if (this.history.length > 50) {
        this.history.shift()
        this.historyIndex--
      }
    },

    undo() {
      if (this.historyIndex > 0) {
        this.historyIndex--
        const snapshot = this.history[this.historyIndex]
        this.elements = JSON.parse(JSON.stringify(snapshot.elements))
        this.lines = JSON.parse(JSON.stringify(snapshot.lines))
        this.selectedIds = snapshot.selectedIds ? [...snapshot.selectedIds] : []
      }
    },

    redo() {
      if (this.historyIndex < this.history.length - 1) {
        this.historyIndex++
        const snapshot = this.history[this.historyIndex]
        this.elements = JSON.parse(JSON.stringify(snapshot.elements))
        this.lines = JSON.parse(JSON.stringify(snapshot.lines))
        this.selectedIds = snapshot.selectedIds ? [...snapshot.selectedIds] : []
      }
    },

    setMode(mode) {
      if (this.mode !== mode) {
        this.resetPathQuery()
      }
      this.mode = mode
      this.selectedIds = []
    },
    
    setSelection(id) {
      this.selectedIds = id ? [id] : []
    },
    
    addSelection(id) {
      if (!this.selectedIds.includes(id)) {
        this.selectedIds.push(id)
      }
    },

    toggleSelection(id) {
      const index = this.selectedIds.indexOf(id)
      if (index === -1) {
        this.selectedIds.push(id)
      } else {
        this.selectedIds.splice(index, 1)
      }
    },
    
    generateName(type) {
      const def = PID_SYMBOLS[type]
      const baseName = def ? def.name : type
      
      // Find all elements with the same type
      const existing = this.elements.filter(e => e.type === type)
      
      // Find the maximum number used in names like "NameN"
      let maxNum = 0
      const regex = new RegExp(`^${baseName}(\\d+)$`)
      
      existing.forEach(e => {
        if (e.name) {
          const match = e.name.match(regex)
          if (match) {
            const num = parseInt(match[1])
            if (num > maxNum) maxNum = num
          }
        }
      })
      
      return `${baseName}${maxNum + 1}`
    },

    addElement(type, x, y, width = null, height = null, record = true) {
      if (type === 'Text') {
         const element = {
            id: uuidv4(),
            type: 'Text',
            name: this.generateName('Text'),
            x: x,
            y: y,
            width: 100,
            height: 30,
            rotation: 0,
            text: '文本',
            fontSize: 16,
            fill: 'black'
         }
         this.elements.push(element)
         if (record) this.recordSnapshot()
         return element
      }

      const def = PID_SYMBOLS[type]
      if (!def) return
      
      let w = width || def.width
      let h = height || def.height

      const squareTypes = ['Lift Terminal Unit', 'Lift Terminal Block', 'Joint']
      if (squareTypes.includes(type)) {
        const size = Math.max(w || 0, h || 0)
        w = size || def.width
        h = size || def.height
      }
      
      const element = {
        id: uuidv4(),
        type,
        name: this.generateName(type),
        x: x - w / 2, // Center
        y: y - h / 2,
        width: w,
        height: h,
        rotation: 0, // New rotation property
        fill: 'none' // Default fill
      }
      
      this.elements.push(element)
      if (record) this.recordSnapshot()
      return element
    },
    
    updateElement(id, props) {
      const index = this.elements.findIndex(e => e.id === id)
      if (index !== -1) {
        // Create a new object to ensure reactivity
        this.elements[index] = { ...this.elements[index], ...props }
      }
    },

    changeSymbol(id, newType) {
      const def = PID_SYMBOLS[newType]
      if (!def) return

      const index = this.elements.findIndex(e => e.id === id)
      if (index !== -1) {
        const el = this.elements[index]
        
        // Keep original size and position
        this.elements[index] = {
          ...el,
          type: newType
        }
        this.recordSnapshot()
      }
    },

    updateLine(id, props) {
      const index = this.lines.findIndex(l => l.id === id)
      if (index !== -1) {
        const line = { ...this.lines[index], ...props }
        // If line has points and endpoints are updated, keep points in sync
        if (line.points && (props.x1 !== undefined || props.y1 !== undefined || props.x2 !== undefined || props.y2 !== undefined)) {
          const newPoints = [...line.points]
          if (props.x1 !== undefined) newPoints[0] = props.x1
          if (props.y1 !== undefined) newPoints[1] = props.y1
          if (props.x2 !== undefined) newPoints[newPoints.length - 2] = props.x2
          if (props.y2 !== undefined) newPoints[newPoints.length - 1] = props.y2
          line.points = newPoints
        }
        this.lines[index] = line
      }
    },
    
    removeElement(id, record = true) {
      const initLen = this.elements.length
      this.elements = this.elements.filter(e => e.id !== id)
      this.selectedIds = this.selectedIds.filter(sid => sid !== id)
      if (record && this.elements.length !== initLen) this.recordSnapshot()
    },
    
    addLine(x1, y1, x2, y2, record = true, props = {}) {
      const line = {
        id: uuidv4(),
        x1, y1, x2, y2,
        type: 'line',
        stroke: '#000000',
        strokeWidth: 2,
        strokeDasharray: '0',
        startElementId: null,
        endElementId: null,
        startConnectedLineIds: [],
        endConnectedLineIds: [],
        ...props
      }
      this.lines.push(line)
      if (record) this.recordSnapshot()
      return line.id
    },
    
    removeLine(id, record = true) {
      const initLen = this.lines.length
      this.lines = this.lines.filter(l => l.id !== id)
      this.selectedIds = this.selectedIds.filter(sid => sid !== id)
      if (record && this.lines.length !== initLen) this.recordSnapshot()
    },

    copy() {
      if (this.selectedIds.length === 0) return
      
      const selectedElements = this.elements.filter(e => this.selectedIds.includes(e.id))
      const selectedLines = this.lines.filter(l => this.selectedIds.includes(l.id))
      
      this.clipboard = {
        elements: JSON.parse(JSON.stringify(selectedElements)),
        lines: JSON.parse(JSON.stringify(selectedLines))
      }
    },

    cut() {
      this.copy()
      this.selectedIds.forEach(id => {
        this.removeElement(id, false)
        this.removeLine(id, false)
      })
      this.recordSnapshot()
      this.selectedIds = []
    },

    paste(x = null, y = null) {
      if (!this.clipboard) return

      // Calculate center of clipboard items to position paste correctly
      let minX = Infinity, minY = Infinity
      
      this.clipboard.elements.forEach(e => {
        minX = Math.min(minX, e.x)
        minY = Math.min(minY, e.y)
      })
      this.clipboard.lines.forEach(l => {
        minX = Math.min(minX, l.x1, l.x2)
        minY = Math.min(minY, l.y1, l.y2)
      })
      
      if (minX === Infinity) { minX = 0; minY = 0; }
      
      const offsetX = x !== null ? x - minX : 20
      const offsetY = y !== null ? y - minY : 20
      
      this.selectedIds = []
      
      this.clipboard.elements.forEach(el => {
        const newEl = {
          ...el,
          id: uuidv4(),
          name: this.generateName(el.type),
          x: el.x + offsetX,
          y: el.y + offsetY
        }
        this.elements.push(newEl)
        this.selectedIds.push(newEl.id)
      })
      
      this.clipboard.lines.forEach(l => {
        const newLine = {
          ...l,
          id: uuidv4(),
          x1: l.x1 + offsetX,
          y1: l.y1 + offsetY,
          x2: l.x2 + offsetX,
          y2: l.y2 + offsetY
        }
        this.lines.push(newLine)
        this.selectedIds.push(newLine.id)
      })
      
      this.recordSnapshot()
    },
    
    clearCanvas() {
      this.elements = []
      this.lines = []
      this.selectedIds = []
      this.backgroundImage = null
      this.imageId = null
      this.recordSnapshot()
    },
    
    bindLinesToElements() {
      const threshold = 8
      
      // Helper: Distance from point (px,py) to segment (x1,y1)-(x2,y2)
      const distToSegment = (px, py, x1, y1, x2, y2) => {
        const l2 = (x2 - x1) ** 2 + (y2 - y1) ** 2
        if (l2 === 0) return Math.hypot(px - x1, py - y1)
        let t = ((px - x1) * (x2 - x1) + (py - y1) * (y2 - y1)) / l2
        t = Math.max(0, Math.min(1, t))
        return Math.hypot(px - (x1 + t * (x2 - x1)), py - (y1 + t * (y2 - y1)))
      }

      const getClosestElement = (x, y) => {
        let min = threshold
        let closestId = null
        
        this.elements.forEach(el => {
           // Skip text elements for line binding
           if (el.type === 'Text') return

           // Check if point is roughly within element bounds (with tolerance)
           if (x >= el.x - threshold && x <= el.x + el.width + threshold &&
               y >= el.y - threshold && y <= el.y + el.height + threshold) {
               
               // Calculate shortest distance from point to the rectangle (0 if inside)
               let dx = Math.max(el.x - x, 0, x - (el.x + el.width));
               let dy = Math.max(el.y - y, 0, y - (el.y + el.height));
               let d = Math.hypot(dx, dy);
               
               if (d < min) { 
                   min = d; 
                   closestId = el.id;
               }
           }
        })
        return closestId
      }

      this.lines.forEach(l => {
          const startId = getClosestElement(l.x1, l.y1)
          const endId = getClosestElement(l.x2, l.y2)
          
          const updates = {}
          // Only update if not already set (or should we overwrite? Overwrite is safer for re-detection)
          if (startId) updates.startElementId = startId
          if (endId) updates.endElementId = endId
          
          if (startId || endId) {
              this.updateLine(l.id, updates)
          }
      })
    },

    bindLinesToLines() {
      const threshold = 6
      
      // Helper: Distance from point (px,py) to segment (x1,y1)-(x2,y2)
      const distToSegment = (px, py, x1, y1, x2, y2) => {
        const l2 = (x2 - x1) ** 2 + (y2 - y1) ** 2
        if (l2 === 0) return Math.hypot(px - x1, py - y1)
        let t = ((px - x1) * (x2 - x1) + (py - y1) * (y2 - y1)) / l2
        t = Math.max(0, Math.min(1, t))
        return Math.hypot(px - (x1 + t * (x2 - x1)), py - (y1 + t * (y2 - y1)))
      }

      // Helper: Check line segment intersection (strict crossing)
      const segmentsIntersect = (a, b, c, d) => {
        const ccw = (p1, p2, p3) => (p3.y - p1.y) * (p2.x - p1.x) > (p2.y - p1.y) * (p3.x - p1.x)
        const p1 = {x: a.x1, y: a.y1}, p2 = {x: a.x2, y: a.y2}
        const p3 = {x: c.x1, y: c.y1}, p4 = {x: c.x2, y: c.y2}
        return (ccw(p1, p3, p4) !== ccw(p2, p3, p4)) && (ccw(p1, p2, p3) !== ccw(p1, p2, p4))
      }

      // Reset connections first
      this.lines.forEach(l => {
        l.startConnectedLineIds = []
        l.endConnectedLineIds = []
      })

      for (let i = 0; i < this.lines.length; i++) {
        for (let j = i + 1; j < this.lines.length; j++) {
           const l1 = this.lines[i]
           const l2 = this.lines[j]
           
           // Check 4 combinations of endpoints (Vertex to Vertex)
           let connected = false
           
           // 1. Start-Start
           if (Math.hypot(l1.x1 - l2.x1, l1.y1 - l2.y1) < threshold) {
              l1.startConnectedLineIds.push(l2.id)
              l2.startConnectedLineIds.push(l1.id)
              connected = true
           }
           // 2. Start-End
           if (Math.hypot(l1.x1 - l2.x2, l1.y1 - l2.y2) < threshold) {
              l1.startConnectedLineIds.push(l2.id)
              l2.endConnectedLineIds.push(l1.id)
              connected = true
           }
           // 3. End-Start
           if (Math.hypot(l1.x2 - l2.x1, l1.y2 - l2.y1) < threshold) {
              l1.endConnectedLineIds.push(l2.id)
              l2.startConnectedLineIds.push(l1.id)
              connected = true
           }
           // 4. End-End
           if (Math.hypot(l1.x2 - l2.x2, l1.y2 - l2.y2) < threshold) {
              l1.endConnectedLineIds.push(l2.id)
              l2.endConnectedLineIds.push(l1.id)
              connected = true
           }

           // Check Collinear Gap (bridging text labels or jumpers)
           if (!connected) {
              const isCollinearAndClose = (a, b) => {
                  const gapThreshold = 18;
                  const alignThreshold = 6;
                   
                   // Check if both are roughly horizontal
                   const isAHor = Math.abs(a.y1 - a.y2) < 15;
                   const isBHor = Math.abs(b.y1 - b.y2) < 15;
                  if (isAHor && isBHor && Math.abs((a.y1 + a.y2)/2 - (b.y1 + b.y2)/2) < alignThreshold) {
                      const midY = (a.y1 + a.y2 + b.y1 + b.y2) / 4;
                      const minX = Math.max(Math.min(a.x1, a.x2), Math.min(b.x1, b.x2));
                      const maxX = Math.min(Math.max(a.x1, a.x2), Math.max(b.x1, b.x2));
                      const gap = minX - maxX;
                      if (gap <= 0) return true;
                      if (gap < gapThreshold) {
                          const rect = { x1: maxX, y1: midY - alignThreshold, x2: minX, y2: midY + alignThreshold };
                          const blocked = this.elements.some(el => {
                              if (el.type === 'Text') return false;
                              const ex1 = el.x, ex2 = el.x + el.width, ey1 = el.y, ey2 = el.y + el.height;
                              return !(ex2 < rect.x1 || ex1 > rect.x2 || ey2 < rect.y1 || ey1 > rect.y2);
                          });
                          if (!blocked) return true;
                      }
                   }
                   
                   // Check if both are roughly vertical
                   const isAVer = Math.abs(a.x1 - a.x2) < 15;
                   const isBVer = Math.abs(b.x1 - b.x2) < 15;
                  if (isAVer && isBVer && Math.abs((a.x1 + a.x2)/2 - (b.x1 + b.x2)/2) < alignThreshold) {
                      const midX = (a.x1 + a.x2 + b.x1 + b.x2) / 4;
                      const minY = Math.max(Math.min(a.y1, a.y2), Math.min(b.y1, b.y2));
                      const maxY = Math.min(Math.max(a.y1, a.y2), Math.max(b.y1, b.y2));
                      const gap = minY - maxY;
                      if (gap <= 0) return true;
                      if (gap < gapThreshold) {
                          const rect = { x1: midX - alignThreshold, y1: maxY, x2: midX + alignThreshold, y2: minY };
                          const blocked = this.elements.some(el => {
                              if (el.type === 'Text') return false;
                              const ex1 = el.x, ex2 = el.x + el.width, ey1 = el.y, ey2 = el.y + el.height;
                              return !(ex2 < rect.x1 || ex1 > rect.x2 || ey2 < rect.y1 || ey1 > rect.y2);
                          });
                          if (!blocked) return true;
                      }
                   }
                   return false;
               };
               
               if (isCollinearAndClose(l1, l2)) {
                   l1.startConnectedLineIds.push(l2.id)
                   l2.startConnectedLineIds.push(l1.id)
                   connected = true
               }
           }

           // Check Vertex to Segment (T-Junctions) or Intersection (Cross)
           if (!connected) {
               // T-Junctions
               if (distToSegment(l1.x1, l1.y1, l2.x1, l2.y1, l2.x2, l2.y2) < threshold) {
                   l1.startConnectedLineIds.push(l2.id)
                   l2.startConnectedLineIds.push(l1.id) 
                   connected = true
               }
               else if (distToSegment(l1.x2, l1.y2, l2.x1, l2.y1, l2.x2, l2.y2) < threshold) {
                   l1.endConnectedLineIds.push(l2.id)
                   l2.startConnectedLineIds.push(l1.id)
                   connected = true
               }
               else if (distToSegment(l2.x1, l2.y1, l1.x1, l1.y1, l1.x2, l1.y2) < threshold) {
                   l2.startConnectedLineIds.push(l1.id)
                   l1.startConnectedLineIds.push(l2.id)
                   connected = true
               }
               else if (distToSegment(l2.x2, l2.y2, l1.x1, l1.y1, l1.x2, l1.y2) < threshold) {
                   l2.endConnectedLineIds.push(l1.id)
                   l1.startConnectedLineIds.push(l2.id)
                   connected = true
               }
               // Cross-Junctions (Intersection)
               else if (segmentsIntersect(l1, null, l2, null)) {
                   // Bind both to 'start' as a generic connection bucket
                   l1.startConnectedLineIds.push(l2.id)
                   l2.startConnectedLineIds.push(l1.id)
                   connected = true
               }
           }
        }
      }
    },

    applyOrientationDefaults() {
      this.elements.forEach(el => {
        // Skip text elements
        if (el.type === 'Text') return

        // Find the group for this element
        const group = SYMBOL_GROUPS.find(g => g.items.includes(el.type))
        if (!group) return

        // Find connected lines
        const connectedLines = this.lines.filter(l => 
          l.startElementId === el.id || l.endElementId === el.id
        )

        let horizontalCount = 0
        let verticalCount = 0

        connectedLines.forEach(l => {
          const dx = Math.abs(l.x1 - l.x2)
          const dy = Math.abs(l.y1 - l.y2)
          // If dx > dy, it's more horizontal than vertical
          if (dx > dy) {
            horizontalCount++
          } else {
            verticalCount++
          }
        })

        // Apply defaults based on connection orientation
        // User requested: "if two horizontal lines connect -> horizontal replacement"
        // "if two vertical lines connect -> vertical replacement"
        // Update: also apply if single line and matches orientation
        
        const isHorizontal = horizontalCount >= 2 || (connectedLines.length === 1 && horizontalCount === 1)
        const isVertical = verticalCount >= 2 || (connectedLines.length === 1 && verticalCount === 1)

        if (isHorizontal) {
          const defaultKey = this.categoryDefaults[`${group.title}_Horizontal`]
          if (defaultKey && defaultKey !== el.type) {
            this.changeSymbol(el.id, defaultKey)
          }
        } else if (isVertical) {
          const defaultKey = this.categoryDefaults[`${group.title}_Vertical`]
          if (defaultKey && defaultKey !== el.type) {
            this.changeSymbol(el.id, defaultKey)
          }
        }
      })
    },
    
    loadDetectionResults(boxes, detectedLines, texts) {
      this.elements = []
      this.lines = []
      
      if (detectedLines) {
        detectedLines.forEach(l => {
          // Handle both array [x1, y1, x2, y2] and object { points: [x1, y1, x2, y2], ... }
          const points = Array.isArray(l) ? l : (l.points || [])
          if (points.length >= 4) {
            const lineId = this.addLine(points[0], points[1], points[points.length-2], points[points.length-1], false)
            // If the line has multiple segments, save the full path
            if (points.length > 4) {
              const line = this.lines.find(x => x.id === lineId)
              if (line) {
                line.points = points
              }
            }
          }
        })
      }
      
      if (boxes) {
        boxes.forEach(box => {
          const label = box.label || box.category
          const bbox = box.bbox
          
          if (label && bbox) {
            const x1 = bbox[0]
            const y1 = bbox[1]
            const x2 = bbox[2]
            const y2 = bbox[3]
            
            const w = x2 - x1
            const h = y2 - y1
            const cx = x1 + w / 2
            const cy = y1 + h / 2
            
            let symbolKey = getSymbolKey(label)

            // Check if there is a category default override
            // 1. Find which group the standard symbol belongs to
            const group = SYMBOL_GROUPS.find(g => g.items.includes(symbolKey))
            
            // 2. If group found and user has set a default for this group
            if (group && this.categoryDefaults[group.title]) {
              // 3. Apply override
              // Remove restriction on protected symbols as per user request to allow overriding Pipeline Connection defaults.
              symbolKey = this.categoryDefaults[group.title]
            }

            const el = this.addElement(symbolKey, cx, cy, w, h, false)
            if (el) {
              if (box.custom_svg) {
                el.custom_svg = box.custom_svg
              }
              if (box.ocr_text) {
                el.text = box.ocr_text
              }
              if (box.score !== undefined) {
                el.score = box.score
              }
            }
          }
        })
      }
      
      // Load OCR texts
      if (texts) {
        texts.forEach(t => {
          this.elements.push({
            id: t.id || uuidv4(),
            type: 'Text',
            name: this.generateName('Text'),
            text: t.text,
            x: t.x,
            y: t.y,
            width: t.width,
            height: t.height,
            rotation: t.rotation || 0,
            fontSize: t.fontSize || 16,
            fill: t.fill || 'black'
          })
        })
      }
      
      // Auto-bind lines to elements
      this.bindLinesToElements()
      
      // Auto-bind lines to lines
      this.bindLinesToLines()

      // Apply orientation-based symbol defaults
      this.applyOrientationDefaults()

      this.recordSnapshot()
    },

    setBackgroundImage(url, width, height) {
      this.backgroundImage = url
      if (width && height) {
        this.canvasWidth = width
        this.canvasHeight = height
      }
    },

    setCanvasSize(width, height) {
      this.canvasWidth = width
      this.canvasHeight = height
    },

    setReferenceImage(url, width, height) {
      this.referenceImage = url
      this.referenceImageWidth = width
      this.referenceImageHeight = height
      // Also resize canvas to match reference image
      if (width && height) {
        this.canvasWidth = width
        this.canvasHeight = height
      }
    },

    setCanvasScale(scale) {
      this.canvasScale = scale
    },

    setReferenceScale(scale) {
      this.referenceScale = scale
    },

    setBackgroundColor(color) {
      this.backgroundColor = color
      // recordSnapshot? Maybe not needed for view settings, but user might want to undo it.
      // Let's assume it's part of the diagram state.
    }
  }
})
