// CPython 3.12 sys.monitoring observer. No clocks, solver objects or policies.
// A callback counts only the program event; callback instructions are excluded
// by sys.monitoring. Counts are Python VM events, NOT hardware/bit operations.
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <array>
#include <cstdint>
#include <string>
#include <unordered_map>
#include <vector>
#include <algorithm>

constexpr int NP=9;
const char* phases[NP]={"startup", "source", "planning", "recognition",
    "numerical", "validation", "publication", "supervision", "control"};
struct Code { int phase=-1; int fraction=-1; std::string filename, name; PyObject* bytes=nullptr; };
struct Frame { PyObject* code; int phase; };
struct Op { uint64_t calls=0, operand_bits=0, limb_products=0, max_bits=0, result_bits=0, max_result_bits=0; std::array<uint64_t,32> bins{}; };
struct Leaf { uint64_t calls=0, sized_calls=0, first_arg_items=0; };
struct CLeaf { std::string name; Leaf phase[NP]; };
std::unordered_map<PyObject*,Code> codes;
std::unordered_map<void*,CLeaf> cfunctions;
std::unordered_map<PyObject*,CLeaf> ctypes;
std::unordered_map<std::string,uint64_t> unmatched;
thread_local std::vector<Frame> stack;
uint64_t instructions[NP][256]={}, starts[NP]={}, gaps=0;
Op rational[NP][8];
const char* opnames[8]={"construct","add","subtract","multiply","divide","power","compare","equal"};
uint64_t calls_py=0, calls_c=0, calls_other=0;
std::string root;

bool contains(const std::string& s,const char* p){return s.find(p)!=std::string::npos;}
Code& entry(PyObject* co) {
    auto it=codes.find(co); if(it!=codes.end())return it->second;
    Code e;
    PyObject* f=PyObject_GetAttrString(co,"co_filename");
    PyObject* n=PyObject_GetAttrString(co,"co_name");
    if(!f||!n) {PyErr_Clear();Py_XDECREF(f);Py_XDECREF(n);return codes.emplace(co,e).first->second;}
    e.filename=PyUnicode_AsUTF8(f);e.name=PyUnicode_AsUTF8(n);Py_DECREF(f);Py_DECREF(n);
    e.bytes=PyCode_GetCode((PyCodeObject*)co);
    if(contains(e.filename,"pgm_work_observer.py")||contains(e.filename,"/benchmarks/work/observer.py"))e.phase=-2;
    else if(e.name=="<module>" || contains(e.filename,"importlib"))e.phase=0;
    else if(contains(e.filename,"/pgm/model/"))e.phase=1;
    else if(contains(e.filename,"/pgm/planning/")||contains(e.filename,"/pgm/policies/"))e.phase=2;
    else if(contains(e.filename,"/signed_evidence.py")) {
        if(e.name=="recognize")e.phase=3;
        else if(e.name=="dyadic_rows")e.phase=6;
        else if(e.name=="execute")e.phase=4;
    }
    else if(contains(e.filename,"/pgm/algorithms/")||contains(e.filename,"/pgm/specialists/"))e.phase=4;
    else if(contains(e.filename,"/pgm/validation/"))e.phase=(e.name=="write_result"?6:5);
    else if(contains(e.filename,"/pgm/runtime/"))e.phase=7;
    else if(contains(e.filename,"/pgm/__main__.py"))e.phase=6;
    else if(contains(e.filename,"/pgm/"))e.phase=8;
    if(contains(e.filename,"/fractions.py")) {
        const char* fs[]={"__new__","_add","_sub","_mul","_div","__pow__","_richcmp","__eq__"};
        for(int j=0;j<8;j++)if(e.name==fs[j])e.fraction=j;
    }
    Py_INCREF(co);
    return codes.emplace(co,std::move(e)).first->second;
}

uint64_t bits(PyObject* x) {
    if(!x)return 0;
    if(PyLong_Check(x)) {size_t b=_PyLong_NumBits(x);if(b==(size_t)-1){PyErr_Clear();return 0;}return b;}
    if(PyFloat_Check(x))return 64;
    // Text has an encoded size, not an integer bit length. Its exact parsed
    // width is observed at the constructor's return instead.
    if(std::string(Py_TYPE(x)->tp_name)=="Fraction") {
        PyObject *n=PyObject_GetAttrString(x,"_numerator"),*d=PyObject_GetAttrString(x,"_denominator");
        auto b=std::max(bits(n),bits(d));Py_XDECREF(n);Py_XDECREF(d);PyErr_Clear();return b;
    }
    return 0;
}

void operands(int phase,int op) {
    PyFrameObject* f=PyEval_GetFrame();if(!f)return;
    const char *a=op==0?"numerator":"a",*b=op==0?"denominator":"b";
    if(op==5||op==7){a="a";b="b";}
    auto variable=[&](const char* name){PyObject* v=PyFrame_GetVarString(f,name);if(!v)PyErr_Clear();return v;};
    PyObject *va=variable(a), *vb=variable(b);
    uint64_t x=bits(va), y=bits(vb);Py_XDECREF(va);Py_XDECREF(vb);
    // _richcmp uses self/other. __pow__ uses a/b in supported CPython 3.12.
    if(op==6){va=variable("self");vb=variable("other");x=bits(va);y=bits(vb);Py_XDECREF(va);Py_XDECREF(vb);}
    auto& v=rational[phase][op];v.calls++;v.operand_bits+=x+y;
    v.limb_products+=((x+29)/30)*((y+29)/30);v.max_bits=std::max(v.max_bits,std::max(x,y));
    unsigned j=0;auto z=std::max(x,y);while(z>1&&j<31){z>>=1;j++;}v.bins[j]++;
}

PyObject* start(PyObject*,PyObject* args) {
    PyObject* co=PyTuple_GET_ITEM(args,0);auto& e=entry(co);
    int p=e.phase==-2||(!stack.empty()&&stack.back().phase==-2)?-2:
          e.phase<0?(stack.empty()?0:stack.back().phase):e.phase;
    stack.push_back({co,p});if(p>=0)starts[p]++;
    if(e.fraction>=0&&p>=0)operands(p,e.fraction);
    Py_RETURN_NONE;
}
PyObject* resume(PyObject* self,PyObject* args){return start(self,args);}
PyObject* finish(PyObject*,PyObject* args){
    PyObject* co=PyTuple_GET_ITEM(args,0);
    if(!stack.empty()&&stack.back().code==co)stack.pop_back();
    else {
        // Monitoring starts in a pre-existing sitecustomize frame; its return
        // has no PY_START. Count unmatched ends, never invent a negative span.
        gaps++;auto& e=entry(co);unmatched[e.filename+":"+e.name]++;
        auto i=std::find_if(stack.rbegin(),stack.rend(),[&](Frame f){return f.code==co;});
        if(i!=stack.rend())stack.erase(i.base()-1,stack.end());
    }
    Py_RETURN_NONE;
}
PyObject* returned(PyObject* self,PyObject* args){
    auto& e=entry(PyTuple_GET_ITEM(args,0));
    int p=stack.empty()?0:stack.back().phase;
    if(e.fraction>=0&&p>=0){auto b=bits(PyTuple_GET_ITEM(args,2));auto& v=rational[p][e.fraction];
        v.result_bits+=b;v.max_result_bits=std::max(v.max_result_bits,b);}
    return finish(self,args);
}
PyObject* instruction(PyObject*,PyObject* args){
    PyObject* co=PyTuple_GET_ITEM(args,0);auto& e=entry(co);
    if(e.phase==-2||(!stack.empty()&&stack.back().phase==-2))Py_RETURN_NONE;
    auto off=PyLong_AsLong(PyTuple_GET_ITEM(args,1));
    int p=stack.empty()?(e.phase<0?0:e.phase):stack.back().phase;
    if(e.bytes&&off>=0&&off<PyBytes_GET_SIZE(e.bytes))instructions[p][(unsigned char)PyBytes_AS_STRING(e.bytes)[off]]++;
    Py_RETURN_NONE;
}
PyObject* call(PyObject*,PyObject* args){
    if(!stack.empty()&&stack.back().phase==-2)Py_RETURN_NONE;
    PyObject* fun=PyTuple_GET_ITEM(args,2);
    if(PyFunction_Check(fun)){calls_py++;Py_RETURN_NONE;}
    if(!PyCFunction_Check(fun)&&!PyType_Check(fun)){calls_other++;Py_RETURN_NONE;}
    calls_c++;
    CLeaf* cached=nullptr;
    if(PyCFunction_Check(fun)){
        auto key=(void*)PyCFunction_GetFunction(fun);auto it=cfunctions.find(key);
        if(it!=cfunctions.end())cached=&it->second;
        else cached=&cfunctions.emplace(key,CLeaf{}).first->second;
    }else{
        auto it=ctypes.find(fun);if(it!=ctypes.end())cached=&it->second;
        else {Py_INCREF(fun);cached=&ctypes.emplace(fun,CLeaf{}).first->second;}
    }
    if(cached->name.empty()){
    PyObject* name=PyObject_GetAttrString(fun,"__qualname__");
    if(!name){PyErr_Clear();name=PyObject_GetAttrString(fun,"__name__");}
    if(!name){PyErr_Clear();Py_RETURN_NONE;}
    PyObject* mod=PyObject_GetAttrString(fun,"__module__");
    std::string key=mod&&PyUnicode_Check(mod)?PyUnicode_AsUTF8(mod):"builtin";Py_XDECREF(mod);PyErr_Clear();
    key+=".";key+=PyUnicode_Check(name)?PyUnicode_AsUTF8(name):"unknown";Py_DECREF(name);
    cached->name=key;
    }
    int p=stack.empty()?0:stack.back().phase;
    auto& v=cached->phase[p];v.calls++;
    PyObject* x=PyTuple_GET_ITEM(args,3);Py_ssize_t n=-1;
    if(PyBytes_CheckExact(x))n=PyBytes_GET_SIZE(x);
    else if(PyUnicode_CheckExact(x))n=PyUnicode_GET_LENGTH(x);
    else if(PyList_CheckExact(x))n=PyList_GET_SIZE(x);
    else if(PyTuple_CheckExact(x))n=PyTuple_GET_SIZE(x);
    else if(PyDict_CheckExact(x))n=PyDict_Size(x);
    if(n>=0){v.sized_calls++;v.first_arg_items+=(uint64_t)n;}
    Py_RETURN_NONE;
}
void set(PyObject* d,const char* k,uint64_t x){PyObject* v=PyLong_FromUnsignedLongLong(x);PyDict_SetItemString(d,k,v);Py_DECREF(v);}
PyObject* snapshot(PyObject*,PyObject*){
    PyObject* out=PyDict_New();PyObject* ps=PyDict_New();
    for(int p=0;p<NP;p++){
        PyObject* d=PyDict_New(),*ops=PyDict_New(),*rs=PyDict_New();uint64_t total=0;
        for(int i=0;i<256;i++)if(instructions[p][i]){set(ops,std::to_string(i).c_str(),instructions[p][i]);total+=instructions[p][i];}
        set(d,"vm_instructions",total);set(d,"frame_entries",starts[p]);PyDict_SetItemString(d,"opcodes",ops);Py_DECREF(ops);
        for(int i=0;i<8;i++){auto& v=rational[p][i];if(!v.calls)continue;
            PyObject* q=PyDict_New();set(q,"calls",v.calls);set(q,"sum_operand_bits",v.operand_bits);
            set(q,"sum_operand_limb_products",v.limb_products);set(q,"max_operand_bits",v.max_bits);
            set(q,"sum_result_bits",v.result_bits);set(q,"max_result_bits",v.max_result_bits);
            PyObject* h=PyDict_New();for(int j=0;j<32;j++)if(v.bins[j])set(h,std::to_string(j).c_str(),v.bins[j]);
            PyDict_SetItemString(q,"log2_max_operand_bits_histogram",h);Py_DECREF(h);PyDict_SetItemString(rs,opnames[i],q);Py_DECREF(q);
        }
        PyDict_SetItemString(d,"rational",rs);Py_DECREF(rs);PyDict_SetItemString(ps,phases[p],d);Py_DECREF(d);
    }
    PyDict_SetItemString(out,"phases",ps);Py_DECREF(ps);
    PyObject* ls=PyDict_New();
    auto leaf=[&](const CLeaf& item){for(int p=0;p<NP;p++){auto& v=item.phase[p];if(!v.calls)continue;
        std::string k=std::string(phases[p])+":"+item.name;PyObject* q=PyDict_GetItemString(ls,k.c_str());
        if(!q){q=PyDict_New();PyDict_SetItemString(ls,k.c_str(),q);Py_DECREF(q);}
        auto add=[&](const char* key,uint64_t value){PyObject* prev=PyDict_GetItemString(q,key);
            set(q,key,value+(prev?PyLong_AsUnsignedLongLong(prev):0));};
        add("calls",v.calls);add("sized_calls",v.sized_calls);add("first_arg_items",v.first_arg_items);
    }};
    for(auto& [k,v]:cfunctions)leaf(v);for(auto& [k,v]:ctypes)leaf(v);
    PyDict_SetItemString(out,"c_call_boundaries",ls);Py_DECREF(ls);
    set(out,"python_calls",calls_py);set(out,"c_calls",calls_c);set(out,"other_calls",calls_other);
    set(out,"unmatched_frame_ends",gaps);set(out,"live_monitor_frames",stack.size());set(out,"code_objects",codes.size());
    PyObject* us=PyDict_New();for(auto& [k,v]:unmatched)set(us,k.c_str(),v);
    PyDict_SetItemString(out,"unmatched_frames",us);Py_DECREF(us);
    return out;
}
PyMethodDef methods[]={{"start",start,METH_VARARGS,nullptr},{"resume",resume,METH_VARARGS,nullptr},
    {"finish",finish,METH_VARARGS,nullptr},{"instruction",instruction,METH_VARARGS,nullptr},
    {"returned",returned,METH_VARARGS,nullptr},
    {"call",call,METH_VARARGS,nullptr},{"snapshot",snapshot,METH_NOARGS,nullptr},{nullptr,nullptr,0,nullptr}};
PyModuleDef module={PyModuleDef_HEAD_INIT,"_pgm_work",nullptr,-1,methods};
PyMODINIT_FUNC PyInit__pgm_work(){return PyModule_Create(&module);}
