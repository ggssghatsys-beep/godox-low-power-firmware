# Values below are internal glyph IDs only while drawing. The LVGL strings, input
# handlers and storage formats are left intact. Order matters for the first two.
baseline_labels={
 'All-Shoot OFF':'群拍','All-Shoot ON':'群拍','Preset':'预设','Step':'步长','Back':'返回',
 'Empty':'空位','Apply':'应用','Save':'保存','Delete':'删除','Clear':'清空','Clear current':'清空当前',
 'Overwrite':'覆盖','Cancel':'取消','Confirm':'确认','Done':'完成','Saved':'已存','Error':'出错',
 '功率':'功率','焦距':'焦距','造型灯':'造型灯','All':'全部','ALL':'全部','Select':'选组',
 'AUTO':'自动','Auto':'自动','OFF':'关','ON':'开','Multi':'频闪','MULTI':'频闪',
 'Godox协议':'神牛协议','Godox':'神牛','Save failed':'保存失败','联调':'联调','Link':'联调','Power':'功率',
 'Groups':'选组','Group':'组别','Count':'次数','Times':'次数','Freq':'频率','Channel':'频道',
 'Level':'亮度','Reset':'复位','次数':'次数','频率':'频率','Sync':'同步','Inter':'间隔','Model':'造型灯','Language':'语言','English':'英文',
 'Transmit':'发射','Receive':'接收','Stock only':'仅原厂','Direct EV':'精准线性','TTL Protocol':'闪光协议','Zoom':'焦距',
}

# Keep the original table and glyph indices for pinned images and stock-X5.
# Standalone OFF falls through translate() to the native renderer.
labels = {k: v for k, v in baseline_labels.items() if k != 'OFF'}


def encoded_entries(mapping, chars):
    return [k.encode() + b'\0' + bytes(36 + chars.index(c) for c in v) + b'\0'
            for k, v in mapping.items()]
