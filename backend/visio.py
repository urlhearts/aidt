
import zipfile
import xml.dom.minidom
import pandas as pd
import os
import re

class VsdxToExcel:
    def __init__(self, vsdx_path, output_path):
        self.vsdx_path = vsdx_path
        self.output_path = output_path
        self.zip_ref = None
        self.master_map = {} # ID -> filename
        self.masters_data = {} # filename -> data
        self.page_map = {} # filename -> page_name/id
        
    def run(self):
        try:
            self.zip_ref = zipfile.ZipFile(self.vsdx_path, 'r')
            print("Parsing masters...")
            self.parse_masters()
            print("Parsing pages...")
            all_shapes = self.parse_all_pages()
            print(f"Extracted {len(all_shapes)} shapes.")
            print("Saving to Excel...")
            self.save_to_excel(all_shapes)
            print(f"Done. Saved to {self.output_path}")
        finally:
            if self.zip_ref:
                self.zip_ref.close()

    def parse_masters(self):
        # 1. Map ID -> r:id from masters.xml
        id_to_rid = {}
        try:
            with self.zip_ref.open('visio/masters/masters.xml') as f:
                dom = xml.dom.minidom.parse(f)
                masters = dom.getElementsByTagName('Master')
                for m in masters:
                    m_id = m.getAttribute('ID')
                    m_name = m.getAttribute('Name')
                    m_name_u = m.getAttribute('NameU')
                    
                    # Try to find RelID
                    r_id = None
                    for i in range(m.attributes.length):
                        attr = m.attributes.item(i)
                        if 'id' in attr.name.lower() and ':' in attr.name:
                            r_id = attr.value
                            break
                    if not r_id:
                        for child in m.childNodes:
                            if child.nodeName == 'Rel':
                                for i in range(child.attributes.length):
                                    attr = child.attributes.item(i)
                                    if 'id' in attr.name.lower() and ':' in attr.name:
                                        r_id = attr.value
                                        break
                    
                    if m_id and r_id:
                        id_to_rid[m_id] = {'rid': r_id, 'name': m_name, 'name_u': m_name_u}
        except Exception:
            pass

        # 2. Map r:id -> filename
        rid_to_file = {}
        try:
            with self.zip_ref.open('visio/masters/_rels/masters.xml.rels') as f:
                dom = xml.dom.minidom.parse(f)
                rels = dom.getElementsByTagName('Relationship')
                for r in rels:
                    rid_to_file[r.getAttribute('Id')] = r.getAttribute('Target')
        except Exception:
            pass

        # 3. Combine
        for m_id, info in id_to_rid.items():
            r_id = info['rid']
            if r_id in rid_to_file:
                filename = "visio/masters/" + rid_to_file[r_id]
                self.master_map[m_id] = filename
                
                # Parse Master Data immediately
                if filename not in self.masters_data:
                    try:
                        with self.zip_ref.open(filename) as f:
                            dom = xml.dom.minidom.parse(f)
                            shapes = dom.getElementsByTagName('Shape')
                            if shapes:
                                data = self._extract_shape_data(shapes[0])
                                data['MasterName'] = info['name']
                                data['MasterNameU'] = info['name_u']
                                self.masters_data[filename] = data
                    except Exception:
                        pass

    def _extract_shape_data(self, shape_node):
        data = {'props': {}, 'users': {}, 'cells': {}, 'text': ''}
        
        # Cells
        for cell in shape_node.getElementsByTagName('Cell'):
            n = cell.getAttribute('N')
            v = cell.getAttribute('V')
            data['cells'][n] = v
            
        # Text
        texts = shape_node.getElementsByTagName('Text')
        if texts:
            t_val = ""
            for node in texts[0].childNodes:
                if node.nodeType == node.TEXT_NODE:
                    t_val += node.nodeValue
            data['text'] = t_val.strip()

        # Sections
        for section in shape_node.getElementsByTagName('Section'):
            n = section.getAttribute('N')
            if n == 'Property':
                for row in section.getElementsByTagName('Row'):
                    row_name = row.getAttribute('N')
                    val = ""
                    label = ""
                    for cell in row.getElementsByTagName('Cell'):
                        if cell.getAttribute('N') == 'Value':
                            val = cell.getAttribute('V')
                        elif cell.getAttribute('N') == 'Label':
                            label = cell.getAttribute('V')
                    data['props'][row_name] = {'value': val, 'label': label}
            elif n == 'User':
                for row in section.getElementsByTagName('Row'):
                    row_name = row.getAttribute('N')
                    val = ""
                    for cell in row.getElementsByTagName('Cell'):
                        if cell.getAttribute('N') == 'Value':
                            val = cell.getAttribute('V')
                    data['users'][row_name] = val
        return data

    def parse_all_pages(self):
        # Find all page files
        page_files = [n for n in self.zip_ref.namelist() if 'visio/pages/page' in n and n.endswith('.xml') and 'pages.xml' not in n]
        
        # Sort nicely (page1, page2, page10)
        def natural_sort_key(s):
            return [int(text) if text.isdigit() else text.lower() for text in re.split('([0-9]+)', s)]
        page_files.sort(key=natural_sort_key)
        
        all_shapes = []
        for i, p_file in enumerate(page_files):
            page_num = i + 1
            print(f"  Processing {p_file} (Page {page_num})...")
            shapes = self.parse_page(p_file, page_num)
            all_shapes.extend(shapes)
        return all_shapes

    def parse_page(self, page_filename, page_num):
        shapes_data = []
        try:
            with self.zip_ref.open(page_filename) as f:
                dom = xml.dom.minidom.parse(f)
                shapes = dom.getElementsByTagName('Shape')
                for shape in shapes:
                    s_id = shape.getAttribute('ID')
                    master_id = shape.getAttribute('Master')
                    
                    local_data = self._extract_shape_data(shape)
                    
                    # Start with Master data if available
                    final_data = {
                        'ID': s_id, 
                        'MasterID': master_id, 
                        'props': {}, 
                        'users': {}, 
                        'cells': {}, 
                        'text': '',
                        'MasterName': ''
                    }
                    
                    if master_id and master_id in self.master_map:
                        m_file = self.master_map[master_id]
                        if m_file in self.masters_data:
                            m_data = self.masters_data[m_file]
                            final_data['props'].update(m_data['props'])
                            final_data['users'].update(m_data['users'])
                            final_data['cells'].update(m_data['cells'])
                            final_data['text'] = m_data['text']
                            final_data['MasterName'] = m_data.get('MasterName', '')

                    # Override with Local
                    final_data['cells'].update(local_data['cells'])
                    if local_data['text']:
                        final_data['text'] = local_data['text']
                    final_data['props'].update(local_data['props'])
                    final_data['users'].update(local_data['users'])
                    
                    # Add Metadata
                    final_data['PageNum'] = page_num
                    
                    shapes_data.append(final_data)
        except Exception as e:
            print(f"Error processing {page_filename}: {e}")
        return shapes_data

    def save_to_excel(self, shapes):
        rows = []
        for s in shapes:
            users = s['users']
            cells = s['cells']
            
            # Construct fields based on 11.xlsx columns
            # Columns: ['ID', '类型', '计算CPU', 'DCS平台类型', '功能块名称', '所属页面', 'InstanceName', 'SegmentName', 'Comment（信号名）', 'PinX', 'PinY', 'Remark', 'GenerateType', 'SymbolType', 'TecFrameType', 'LocalID', 'SymbolPara', 'GUID', 'Title', 'NodeText', 'Page', '是否裁判节点']
            
            segment_name = users.get('SegmentName', '')
            local_id = users.get('LocalID', '')
            
            # Derived ID
            if segment_name and local_id:
                row_id = f"{segment_name}#{local_id}"
            else:
                row_id = f"Shape_{s['ID']}"
                
            # Filter empty rows? Only include if it has interesting data (e.g. LocalID)
            # If a shape doesn't have LocalID, it might be a connector or basic shape.
            if not local_id:
                continue

            instance_name = users.get('InstanceName', '')
            
            # Guess Type from InstanceName (e.g. "GSC_2" -> "GSC")
            type_val = instance_name.rsplit('_', 1)[0] if '_' in instance_name else instance_name
            # Extract and convert PinX/PinY/Width/Height
            # Visio internal units are usually inches. 1 inch = 25.4 mm.
            def convert_to_mm(val_str):
                try:
                    if not val_str: return ''
                    val_float = float(val_str)
                    # Convert inch to mm, round to 2 or 3 decimal places
                    return round(val_float * 25.4, 3)
                except ValueError:
                    return val_str

            pin_x_mm = convert_to_mm(cells.get('PinX', ''))
            pin_y_mm = convert_to_mm(cells.get('PinY', ''))

            row = {
                'ID': row_id,
                '类型': type_val, 
                '计算CPU': '', # Unknown source
                'DCS平台类型': '', # Unknown source
                '功能块名称': s.get('MasterName', ''),
                '所属页面': s['PageNum'], # Using Page Number
                'InstanceName': instance_name,
                'SegmentName': segment_name,
                'Comment（信号名）': users.get('Comment', ''),
                'PinX': pin_x_mm,
                'PinY': pin_y_mm,
                'Remark': '', # Unknown
                'GenerateType': users.get('GenerateType', ''),
                'SymbolType': users.get('SymbolType', ''),
                'TecFrameType': users.get('TecFrameType', ''),
                'LocalID': local_id,
                'SymbolPara': users.get('SymbolPara', ''),
                'GUID': users.get('GUID', ''),
                'Title': '', # Unknown
                'NodeText': s['text'],
                'Page': s['PageNum'],
                '是否裁判节点': '' # Unknown
            }
            rows.append(row)
            
        df = pd.DataFrame(rows)
        # Reorder columns to match 11.xlsx if possible
        target_cols = ['ID', '类型', '计算CPU', 'DCS平台类型', '功能块名称', '所属页面', 'InstanceName', 'SegmentName', 'Comment（信号名）', 'PinX', 'PinY', 'Remark', 'GenerateType', 'SymbolType', 'TecFrameType', 'LocalID', 'SymbolPara', 'GUID', 'Title', 'NodeText', 'Page', '是否裁判节点']
        
        # Add missing columns
        for col in target_cols:
            if col not in df.columns:
                df[col] = ''
                
        # Select and reorder
        df = df[target_cols]
        
        df.to_excel(self.output_path, index=False)