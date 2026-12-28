ObjC.import('Quartz');
function run(argv) {
  var d = $.PDFDocument.alloc.initWithURL($.NSURL.fileURLWithPath(argv[0]));
  if (d.isNil()) return '[unreadable PDF]';
  var out = [];
  for (var i = 0; i < d.pageCount; i++) out.push('[page ' + (i + 1) + ']\n' + ObjC.unwrap(d.pageAtIndex(i).string));
  return out.join('\n');
}
