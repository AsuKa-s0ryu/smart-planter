#ifndef OFFICE_EDITOR_V21_H
#define OFFICE_EDITOR_V21_H
typedef struct { unsigned char hour,minute,phase; } TimeEditor;
static TimeEditor editor;
static void editor_begin(unsigned char hour,unsigned char minute)
{
    editor.hour=hour; editor.minute=minute; editor.phase=0;
}
/* 0=continue editing, 1=commit both fields, 2=cancel both fields. */
static unsigned char editor_key(unsigned char key)
{
    unsigned char value=editor.phase ? editor.minute:editor.hour;
    unsigned char maximum=editor.phase ? 59:23;
    if(key==4) return 2;
    if(key==3) { if(!editor.phase) { editor.phase=1; return 0; } return 1; }
    if(key==1) value=value==maximum ? 0:value+1;
    if(key==2) value=value ? value-1:maximum;
    if(editor.phase) editor.minute=value; else editor.hour=value;
    return 0;
}
#endif
