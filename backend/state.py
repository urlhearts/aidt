from typing import List, Dict, Any

# Global State
boxes: List[Dict[str, Any]] = []
lines: List[Dict[str, Any]] = []
texts: List[Dict[str, Any]] = []
current_image_path: str = None

# Constants
CATEGORY_COLORS = {
    'Cable': '#2C3E50',
    'Shield Ground': '#27AE60',
    'Resistance': '#E67E22',
    'QR Code': '#F39C12',
    'Digital Control Equipment': '#2980B9',
    'Switch': '#8E44AD',
    'Connector': '#16A085',
    'Other': '#95A5A6',
    'Lift Terminal Unit': '#FD79A8',
    'Lift Terminal Block': '#74B9FF',
    'Joint': '#F1C40F',
    'Lamp': '#FDCB6E',
    'Logo': '#A569BD'
}

CATEGORY_CN_MAP = {
    'Cable': '电缆',
    'Shield Ground': '屏蔽接地',
    'Resistance': '电阻',
    'QR Code': '浪涌吸收器',
    'Digital Control Equipment': '数字控制设备',
    'Switch': '开关',
    'Connector': '连接器',
    'Other': '其他',
    'Lift Terminal Unit': '升降终端单元',
    'Lift Terminal Block': '升降接线端子',
    'Joint': '接头',
    'Lamp': '灯'
}

CATEGORY_KEYWORDS = {
    'Cable': ['Cable', '电缆'],
    'Shield Ground': ['Shield Ground', '屏蔽接地', 'Ground'],
    'Resistance': ['Resistance', '电阻'],
    'QR Code': ['QR Code', '二维码'],
    'Digital Control Equipment': ['digital control equipment', '数字控制设备', 'digital'],
    'Switch': ['Switch', '开关'],
    'Connector': ['Connector', '连接器'],
    'Other': ['Other', '其他'],
    'Lift Terminal Unit': ['Lift Terminal Unit', '升降终端单元'],
    'Lift Terminal Block': ['Lift Terminal Block', '升降接线端子'],
    'Joint': ['Joint', '接头'],
    'Lamp': ['Lamp', '灯'],
    'Logo': ['Logo', '图标'],
}
