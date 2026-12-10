"""Generate original, editable Photoshop templates without bundled fonts or photographs."""
import copy
import json
from pathlib import Path

from .core import json_text

DEFAULTS = {
    'title': '把故事写在路上', 'subtitle': '交流 · 观察 · 成长', 'year': '2026',
    'font': 'MicrosoftYaHei', 'accent': '665489', 'paper': 'FFFAF0', 'soft': 'DED0F1',
    'canvas': {'width': 2000, 'height': 2905, 'horizontal_height': 900, 'gap': 5,
               'square_top': 905, 'square_height': 2000},
    'description': 'Original generic template: upper landscape + lower square; separate upper/lower episode variants.',
}


def specification(period='上', title=None, subtitle=None, font=None):
    if period not in ('上', '下'):
        raise ValueError('period只能是上或下')
    data = copy.deepcopy(DEFAULTS)
    for key, value in [('title', title), ('subtitle', subtitle), ('font', font)]:
        if value is not None:
            if (not isinstance(value, str) or not value.strip() or len(value) > 100
                    or any(ord(c) < 32 for c in value)):
                raise ValueError(key + '需要1–100字')
            data[key] = value
    data['period'] = period
    data['label'] = period + '篇'
    return data


def jsx(data, output_directory=None):
    """Self-contained JSX: prompts for output folder, creates a fresh doc, never edits an open doc."""
    config = json.dumps(data, ensure_ascii=True)
    directory = ('new Folder(' + json.dumps(str(Path(output_directory).resolve()), ensure_ascii=True) + ')'
                 if output_directory is not None else 'Folder.selectDialog("选择新输出目录（保留全部旧文件）")')
    return '''#target photoshop
(function () {
var c = CONFIG;
var directory = OUTPUT_DIRECTORY;
if (!directory) return "Cancelled";
if (!directory.exists) throw new Error("Output directory must exist");
var slug = c.period === "上" ? "upper" : "lower";
var stem = "xiumi-cover-" + slug;
var names = [stem + ".psd", stem + "-horizontal.png", stem + "-square.png", stem + "-preview.png", stem + "-verification.json"];
for (var i = 0; i < names.length; i++) if (File(directory.fsName + "/" + names[i]).exists) throw new Error("Output exists: " + names[i]);
var oldUnits = app.preferences.rulerUnits;
var oldDialogs = app.displayDialogs;
var oldHistory = app.preferences.numberOfHistoryStates;
var doc = null, reopened = null, temporary = null, stage = "create document";
var original = app.documents.length ? app.activeDocument : null;
try {
app.preferences.rulerUnits = Units.PIXELS;
app.displayDialogs = DialogModes.NO;
// With no user documents open, keep only one undo state while generating.
// Restore the preference afterwards; never truncate an existing document's history.
if(!original) app.preferences.numberOfHistoryStates = 1;
var scale = 1;
doc = app.documents.add(c.canvas.width*scale, c.canvas.height*scale, 72, stem, NewDocumentMode.RGB, DocumentFill.TRANSPARENT);
function color(hex) { var s = new SolidColor(); s.rgb.hexValue = hex; return s; }
function rect(group, name, x, y, w, h, hex) {
 stage = group.name + "/" + name;
 x*=scale;y*=scale;w*=scale;h*=scale;
 // Vector solid-color rectangles stay editable and avoid full-canvas raster fills.
 doc.activeLayer = group;
 var make = new ActionDescriptor(), ref = new ActionReference();
 ref.putClass(stringIDToTypeID("contentLayer")); make.putReference(charIDToTypeID("null"),ref);
 var content = new ActionDescriptor(), fill = new ActionDescriptor(), rgb = new ActionDescriptor();
 var s = color(hex);
 rgb.putDouble(charIDToTypeID("Rd  "),s.rgb.red);rgb.putDouble(charIDToTypeID("Grn "),s.rgb.green);rgb.putDouble(charIDToTypeID("Bl  "),s.rgb.blue);
 fill.putObject(charIDToTypeID("Clr "),charIDToTypeID("RGBC"),rgb);
 content.putObject(charIDToTypeID("Type"),stringIDToTypeID("solidColorLayer"),fill);
 var shape = new ActionDescriptor();
 shape.putUnitDouble(charIDToTypeID("Top "),charIDToTypeID("#Pxl"),y);shape.putUnitDouble(charIDToTypeID("Left"),charIDToTypeID("#Pxl"),x);
 shape.putUnitDouble(charIDToTypeID("Btom"),charIDToTypeID("#Pxl"),y+h);shape.putUnitDouble(charIDToTypeID("Rght"),charIDToTypeID("#Pxl"),x+w);
 content.putObject(charIDToTypeID("Shp "),charIDToTypeID("Rctn"),shape);
 make.putObject(charIDToTypeID("Usng"),stringIDToTypeID("contentLayer"),content);
 executeAction(charIDToTypeID("Mk  "),make,DialogModes.NO);
 var layer = doc.activeLayer; layer.name = name;
 if(layer.parent !== group) layer.move(group,ElementPlacement.INSIDE);
 return layer;
}
var fallbackUsed = false;
function text(group, name, value, x, baseline, size, hex) {
 stage = group.name + "/" + name;
 var layer = group.artLayers.add(); layer.kind = LayerKind.TEXT; layer.name = name;
 var t = layer.textItem; t.size = UnitValue(size*scale,"pt"); t.position = [x*scale, baseline*scale]; t.color = color(hex);
 try { t.font = c.font; if(t.font !== c.font) fallbackUsed = true; } catch(e) { fallbackUsed = true; }
 t.contents = value;
 return layer;
}
function fit(layer, width, height) {
 var b = layer.bounds, w = b[2].as("px")-b[0].as("px"), h = b[3].as("px")-b[1].as("px");
 var ratio = Math.min(1, width*scale/Math.max(1,w), height*scale/Math.max(1,h));
 if (ratio < 1) layer.textItem.size = layer.textItem.size.as("pt") * ratio;
 if (layer.textItem.size.as("pt") < 28*scale) throw new Error("Text too long for readable cover: shorten title/subtitle");
}
function panel(name, y, height, square) {
 var group = doc.layerSets.add(); group.name = name; group.visible = false;
 rect(group, "01 Paper", 0, y, 2000, height, c.paper);
 rect(group, "02 Color field", square ? 1250 : 950, y, square ? 750 : 1050, height, c.soft);
 var px = square ? 130 : 970, py = y + (square ? 1050 : 160), pw = square ? 1740 : 900, ph = square ? 780 : 620;
 rect(group, "03 Photo backing", px-12, py-12, pw+24, ph+24, "FFFFFF");
 rect(group, "04 Replace photo here", px, py, pw, ph, "C9DDD8");
 text(group, "05 Photo placeholder", "PHOTO / 替换为你的原图", px+65, py+ph/2, 38, c.accent);
 var titleY = y+(square?400:350), subtitleY = y+(square?615:560);
 text(group, "06 Year (editable)", c.year, 120, y+(square?160:125), 70, c.accent);
 fit(text(group, "07 Title (editable)", c.title, 120, titleY, square?140:105, c.accent), square?1740:740, 180);
 fit(text(group, "08 Subtitle regular (editable)", c.subtitle, 120, subtitleY, 45, c.accent), square?1740:740, 80);
 rect(group, "09 Episode label backing", square?1540:590, y+70, 330, 110, c.accent);
 var tag = text(group, "10 Episode label (editable)", c.label, 0, y+140, 55, "FFFFFF");
 var b = tag.bounds; var centerX = (square?1540:590)+165, centerY=y+125;
 tag.translate(centerX*scale-(b[0].as("px")+b[2].as("px"))/2, centerY*scale-(b[1].as("px")+b[3].as("px"))/2);
 return group;
}
var topPanel = panel("TOP - landscape 2000x900",0,900,false);
var bottomPanel = panel("BOTTOM - square 2000x2000",905,2000,true);
var guideGroup = doc.layerSets.add(); guideGroup.name = "DIVIDER - do not export as cover";
rect(guideGroup,"5px separator",0,900,2000,5,"FFFFFF");
doc.guides.add(Direction.HORIZONTAL, UnitValue(900,"px"));
doc.guides.add(Direction.HORIZONTAL, UnitValue(905,"px"));
stage = "show completed panels";
topPanel.visible = true; bottomPanel.visible = true;
var ps = new PhotoshopSaveOptions(); ps.layers = true; ps.embedColorProfile = true;
stage = "save PSD";
doc.saveAs(File(directory.fsName+"/"+stem+".psd"), ps, true, Extension.LOWERCASE);
var png = new PNGSaveOptions();
function exportCrop(name, bounds) {
 temporary = doc.duplicate(name, false);
 temporary.crop(bounds); temporary.saveAs(File(directory.fsName+"/"+stem+"-"+name+".png"), png, true, Extension.LOWERCASE);
 temporary.close(SaveOptions.DONOTSAVECHANGES); temporary = null;
}
exportCrop("horizontal",[0,0,2000,900]);
exportCrop("square",[0,905,2000,2905]);
temporary = doc.duplicate("preview", false); temporary.resizeImage(UnitValue(600,"px"));
temporary.saveAs(File(directory.fsName+"/"+stem+"-preview.png"),png,true,Extension.LOWERCASE); temporary.close(SaveOptions.DONOTSAVECHANGES); temporary = null;
doc.close(SaveOptions.DONOTSAVECHANGES); doc = null;
reopened = app.open(File(directory.fsName+"/"+stem+".psd"));
var editable = 0;
function count(group) { for(var j=0;j<group.artLayers.length;j++) if(group.artLayers[j].kind===LayerKind.TEXT) editable++; for(var k=0;k<group.layerSets.length;k++) count(group.layerSets[k]); }
count(reopened);
var verified = reopened.width.as("px")===2000 && reopened.height.as("px")===2905 && editable===10;
reopened.close(SaveOptions.DONOTSAVECHANGES); reopened = null;
if(!verified) throw new Error("Reopen verification failed");
var receipt = File(directory.fsName+"/"+stem+"-verification.json"); receipt.encoding="UTF8";receipt.open("w");
receipt.write('{"width":2000,"height":2905,"editable_text_layers":'+editable+',"reopened":true,"font_fallback":'+fallbackUsed+'}');receipt.close();
return "Created editable PSD and separate exports; reopened verified; text layers="+editable;
} catch(e) {
 throw new Error("Template stage " + stage + ": " + e.message);
} finally {
 if(temporary) { try { temporary.close(SaveOptions.DONOTSAVECHANGES); } catch(ignore0) {} }
 if(reopened) { try { reopened.close(SaveOptions.DONOTSAVECHANGES); } catch(ignore1) {} }
 if(doc) { try { doc.close(SaveOptions.DONOTSAVECHANGES); } catch(ignore) {} }
 app.preferences.rulerUnits = oldUnits; app.displayDialogs = oldDialogs;
 if(!original) app.preferences.numberOfHistoryStates = oldHistory;
 if(original) { try { app.activeDocument = original; } catch(ignore2) {} }
}
})();
'''.replace('var directory = OUTPUT_DIRECTORY;', 'var directory = ' + directory + ';').replace('CONFIG', config)


def create_template(output, period='both', title=None, subtitle=None, font=None):
    root = Path(output).expanduser().resolve()
    if root.exists():
        raise ValueError('输出须为新目录，避免覆盖旧模板')
    periods = ('上', '下') if period == 'both' else (period,)
    specs = [specification(p, title, subtitle, font) for p in periods]
    root.mkdir(parents=True)
    for spec in specs:
        name = 'upper' if spec['period'] == '上' else 'lower'
        (root / (name + '.json')).write_text(json_text(spec), encoding='utf-8')
        (root / (name + '.jsx')).write_text(jsx(spec), encoding='utf-8')
    (root / 'README.txt').write_text(
        '原创公众号头图模板：上横2000×900、下方2000×2000、间隔5px，总画布2000×2905。\n'
        'upper/lower是上篇和下篇，两套均有横方双版式；不表示把组合图作为单张封面。\n'
        '在Photoshop的 文件→脚本→浏览 运行JSX，选择新的输出目录。每次新建文档，文字可编辑；\n'
        '生成PSD、横方PNG和预览，重新打开PSD验证10个文字层。字体未打包，缺失时记录fallback。\n'
        '也可用已安装的Photoshop MCP执行此JSX；本地包内执行器接法见项目文档。\n'
        '修改文字、替换照片后分别检查横方版，不截组合图上传。示例不含真实照片或品牌素材。\n', encoding='utf-8')
    return {'directory': str(root), 'periods': list(periods), 'canvas': DEFAULTS['canvas'],
            'native_psd_created': False, 'next': 'Run JSX in Photoshop to create native editable PSDs.'}
