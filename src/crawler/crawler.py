'''
Created on Oct 27, 2013

@author: karurosu
'''

import os
import ast
import sqlite3
import shutil

class Import(object):
    def __init__(self, stm, names):
        self.stm = stm
        self.names = list(names)
        self.abspath = None
        self.level = -1
        self.alias = None
        self.relative = False

class Call(object):
    def __init__(self, name, context):
        self.name = name
        self.context = context
        self.function = None
    
    def __repr__(self):
        return self.context+"->"+self.name if self.context else "(null)->"+self.name

class Module(object):
    def __init__(self, name, path, parent):
        self.name = name
        self.path = path
        self.parent = parent
        
        self.imports = []
        self.defines = []
        self.calls = []
        
        #DB stuff
        self.dbid = None
        
class Function(object):
    def __init__(self, name, module):
        self.name = name
        self.ambiguous = 0
        self.module = module
        self.dbid = None

class DataBase(object):
    def __init__(self, database):
        self.db = sqlite3.connect(database)
        self.path = database
    
    def open(self):
        self.c = self.db.cursor()
        
    def addFile(self, name):
        self.c.execute("INSERT INTO File (Name) VALUES('"+str(name)+"')")
        return self.c.lastrowid
    
    def addModule(self, name, fileid):
        self.c.execute("INSERT INTO Module (Name, IDFile) VALUES('"+str(name)+"', "+str(fileid)+")")
        return self.c.lastrowid
    
    def addInclude(self, idorigin, idtarget):
        self.c.execute("INSERT INTO IncludesOnModule (IDModule, IDIncludeModule) VALUES("+str(idorigin)+", "+str(idtarget)+")")
        return self.c.lastrowid
    
    def addFunction(self, name, module, ambiguous):
        self.c.execute("INSERT OR IGNORE INTO Function (Name, IDModule, Ambiguous) VALUES('"+str(name)+"',"+str(module)+", "+str(ambiguous)+")")
        return self.c.lastrowid
    
    def addCall(self, function, module):
        """
        self.c.execute("SELECT (id, NumUsed) from RRFunction WHERE IDFunction="+str(function)+" AND IDModule="+str(module))
        if self.c.rowcount != 1:
            self.c.execute("INSERT INTO RRFunction (IDFunction, IDModule, NumUsed) VALUES("+str(function)+","+str(module)+",1)")
            return self.c.lastrowid
        else:
            r = self.c.fetchone()
            count = r[1]
            count += 1
            self.execute("UPDATE RRFunction SET NumUsed="+str(count)+" WHERE id="+str(count[0]))
            return
        """
        #Super query de myr
        function = str(function)
        module = str(module)
        self.c.execute("INSERT OR REPLACE INTO RRFunction (IDFunction, IDModule, ID, NumUsed)  VALUES ("+function+","+module+",COALESCE((SELECT ID FROM RRFunction WHERE IDFunction = "+function+" and IDModule = "+module+"), Null),COALESCE((SELECT NumUsed FROM RRFunction WHERE IDFunction = "+function+" and IDModule = "+module+")+1, 1))")
        return self.c.lastrowid
    
    def close(self):
        self.db.commit()
        self.c.close()
        self.db.close()

class Crawler(object):
    def __init__(self, app, database):
        self.app = os.path.abspath(app)
        #List of modules, indexed by absolute path
        self.modules = {}
        #Top level module names
        self.topLevel = []
        self.functions = {}
        self.database = DataBase(database)
        self.appname = os.path.split(self.app)[1]
        
    def crawl(self):
        print "Crawling",self.appname, self.app
        self.database.open()
        
        if not self.findFiles():
            print "Error building file list, aborting!"
            return False
        
        calls = 0
        imports = 0
        defines = 0
        
        for f in self.modules.values():
            r = self.scanFile(f)
            if not r[0]:
                print "Error parsing file:", f.name
                return False
            calls += r[2]
            imports += r[1]
            defines += r[3]
        
        print "Totals: Imports:",imports,"Calls:",calls,"Defines:",defines
        
        if not self.resolveIncludes():
            print "Error resolving path, aborting!"
            return False
        
        if not self.removeMissing():
            print "Error removing missing imports, aborting!"
            return False
        
        if not self.matchCalls():
            print "Error matching calls, aborting!"
            return False
        
        if not self.saveToDB():
            print "Error saving to db, aborting!"
            return False
        
        self.database.close()
    
    def saveToDB(self):
        print
        print ">> Saving to db", self.database.path
        
        cc = 0
        sc = 0
        sm = 0
        sf = 0
        si = 0
        for module in self.modules.values():
            print "Saving module",module.name
            sm += 1
            for function in module.defines:
                sf += 1
                #print "Saving function", module.name,"->",function.name
                function.dbid = self.database.addFunction(function.name, module.dbid, function.ambiguous)
            
            for include in module.imports:
                tmodule = self.modules[include.abspath]
                #print "Saving include from",module.name,"to",tmodule.name
                self.database.addInclude(module.dbid, tmodule.dbid)
                si += 1
        
        for module in self.modules.values():
            for call in module.calls:
                cc += 1
                if call.function is not None:
                    #print "Saving call",call.function.name,"in module",module.name
                    sc += 1
                    self.database.addCall(call.function.dbid, module.dbid)
                else:
                    #print "Unmatched call", call
                    pass
        
        perc = round((sc*100.0)/cc, 2)/100
        print "Saved:",sm, "modules,",sf,"functions,",si, "includes and",sc,"out of",cc, "calls", "({0:.2%})".format(perc)
        return True
    
    def scanFile(self, module):
        print
        print ">>Scanning",module.name,"->",module.path
        
        calls = 0
        defines = 0
        imports = 0
        
        with open(module.path) as f:
            code = f.read()
        
        tree = ast.parse(code, module.path)
        
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import)):
                for name in node.names:
                    #print "Direct Import:",name.name,
                    i = Import(name.name, [])
                    #Check for alias
                    if "asname" in name._fields and name.asname:
                        i.alias = name.asname
                        print "Alias:",i.alias,
                    #print
                    module.imports.append(i)
                    imports += 1
                continue
            
            if isinstance(node, (ast.ImportFrom)):
                #print "From Import:",node.module
                names = []
                for name in node.names:
                    names.append(name.name)
                    
                i = Import(node.module, names)
                if "level" in node._fields:
                    i.level = node.level
                module.imports.append(i)
                imports += 1
                continue
            
            if isinstance(node, (ast.Call)):
                if "attr" in node.func._fields:
                    #Try to get path
                    v = node.func.value
                    pth = []
                    while True:
                        if "value" in v._fields:
                            if "attr" not in v._fields:
                                print "No attr"
                                break
                            pth.append(v.attr)
                            v = v.value
                        else:
                            if "id" not in v._fields:
                                print "Cannot get information"
                                if "func" not in v._fields:
                                    break
                                v = v.func
                                continue
                            pth.append(v.id)
                            break
                    if pth != []:
                        context = ".".join(reversed(pth))
                    else:
                        context = None
                    #print "Call:",context,node.func.attr
                    module.calls.append(Call(node.func.attr, context))
                    calls += 1
                
                elif "id" in node.func._fields:
                    #print "Call:",node.func.id
                    module.calls.append(Call(node.func.id, None))
                    calls += 1
                else:
                    print "No name"
                continue
            
            if isinstance(node, (ast.FunctionDef)):
                if node.name.startswith("__") and node.name.startswith("__"):
                    print "Definition of private function/method:",node.name
                    continue
                
                #print "Function definition:", node.name
                fx = Function(node.name, module)
                module.defines.append(fx)
                if node.name in self.functions:
                    self.functions[node.name].append(fx)
                else:
                    self.functions[node.name] = [fx]
                defines += 1
                continue
            
            if isinstance(node, (ast.ClassDef)):
                #print "Class definition:", node.name
                fx = Function(node.name, module)
                module.defines.append(fx)
                if node.name in self.functions:
                    self.functions[node.name].append(fx)
                else:
                    self.functions[node.name] = [fx]
                defines += 1
                continue
        
        print "Done."
        
        #Add to db
        fileid = self.database.addFile(module.path)
        moduleid = self.database.addModule(module.name, fileid)
        module.dbid = moduleid
        
        return (True,imports,calls,defines)
                
    def findFiles(self):
        print "Building file list..."
        if not os.path.exists(self.app):
            raise ValueError("Cannot open app")
        
        for root, folders, files in os.walk(self.app):
            #Find relative path
            p = root
            rel = []
            while p != self.app:
                p = os.path.split(p)
                rel.append(p[1])
                p = p[0]
                if p == '':
                    print "Error in path!"
                    return False
                
            rel = ".".join(reversed(rel)) if rel != [] else ""
            
            if rel == "":
                for folder in folders:
                    print "Adding top level name:",folder
                    self.topLevel.append(folder)
            
            for file in files:
                name = file.rsplit(".",1)
                if len(name) == 1 or name[1] != "py":
                    continue
                
                if name[0] == "__init__":
                    if rel != "":
                        name = rel
                    else:
                        name = self.appname
                else:
                    name = ".".join([rel,name[0]]) if rel != "" else name[0]
                
                if rel == "":
                    #print "Adding top level name:",name
                    self.topLevel.append(name)
                
                m = Module(name, os.path.join(root,file), rel)
                
                if name in self.modules:
                    print "Repeated module found", name
                    return False
                
                print "Adding module",name, "defined in:", file
                self.modules[name] = m
                
        print "Done. Modules:",len(self.modules)
        return True
    
    def _checkModule(self, module):
        path = [self.app]+module.split(".")
        mpath = os.path.join(*path)
        
        return os.path.exists(mpath) or os.path.exists(mpath+".py")
    
    def resolveIncludes(self):
        """
        Resolve includes to their absolute path
        """
        imports = 0
        print
        print ">>Fixing import paths"
        for module in self.modules.values():
            finalincludes = []
            for include in module.imports:
                if include.level == -1:
                    #direct include
                    baseimport = include.stm.split(".",1)[0]
                    if baseimport not in self.topLevel:
                        baseimport = module.parent+"."+baseimport if module.parent != "" else baseimport
                        if self._checkModule(baseimport):
                            include.abspath = module.parent+"."+include.stm if module.parent != "" else include.stm
                            #print "Fixed path for:", include.abspath, "imported in:", module.name
                            finalincludes.append(include)
                        else:
                            print "Ignoring, path for relative include:", include.stm, "imported in:", module.name,"cannot be found at:",baseimport, "(Probably external)"
                        
                    else:
                        include.abspath = include.stm
                        #print "No need to fix:", include.abspath, "imported in:", module.name
                        finalincludes.append(include)
                    
                else:
                    if module.parent == "" and include.level != 0:
                        print "Relative import beyond scope, skipping import:",include.stm
                    
                    baseimport = module.parent
                    #print "Processing relative include:", include.stm,"with level:", include.level,"and parent:",baseimport
                    
                    lvl = include.level/2
                    
                    for _ in range(lvl):
                        baseimport = baseimport.rsplit(".",1)
                        if len(baseimport) == 1:
                            baseimport = ""
                        else:
                            baseimport = baseimport[0]
                    
                    if include.stm:
                        head = include.stm.split(".",1)[0]
                        if head in self.topLevel:
                            baseimport = include.stm
                        else:
                            baseimport = baseimport+"."+include.stm if baseimport != "" else include.stm
                    
                    #expand names
                    for name in include.names:
                        newname = baseimport+"."+name if baseimport != "" else name
                        spltname = newname.split(".",1)
                        
                        #If the import includes the app
                        if spltname[0] == self.appname:
                            newname = spltname[1]
                        
                        i = Import(newname, [])
                        i.abspath = newname
                        i.relative = True
                        #print "Expanded import:", i.abspath, "imported in:", module.name
                        finalincludes.append(i)
                        
            module.imports = finalincludes
            imports += len(finalincludes)
                
        print "Done!. Processed:",imports,"imports"
        return True
    
    def removeMissing(self):
        """
        Remove includes to modules missing or outside the app (system, external, etc)
        """
        print
        print ">>Removing external imports and rewriting imports"
        
        for module in self.modules.values():
            filtered = []
            for include in module.imports:
                if include.abspath is None:
                    print "Removed Import:", include.abspath, "from:", module.name,"removed (unresolved path)."
                    continue
                if include.abspath in self.modules.keys():
                    filtered.append(include)
                    continue
                
                #remove last part and try again
                old = include.abspath
                include.abspath = include.abspath.rsplit(".",1)[0]
                
                if include.abspath in self.modules.keys():
                    #print "Rewrote path for import",old,"to:",include.abspath,"in module:",module.name
                    filtered.append(include)
                else:
                    print "Removed Import:", include.abspath, "from:", module.name,"removed (external)."
                    
            module.imports =filtered
        
        print "Done!"
        return True
    
    def matchCalls(self):
        """
        Try to guess which module owns which call.
        """
        print
        print ">>Matching calls"
        
        calls = 0
        
        for module in self.modules.values():
            for call in module.calls:
                calls += 1
                #if we have context, lets try matching as is
                matched = False
                if call.context:
                    tmodule = None
                    if call.context in self.modules.keys():
                        #Try to locate the function
                        tmodule = self.modules[call.context]
                        #print "Found direct match for call:",call,"to module:",tmodule.name
                    else:
                        for include in module.imports:
                            if include.stm == call.context or call.context == include.alias:
                                tmodule = self.modules[include.abspath]
                                #print "Found indirect match for call:", call,"to module:",tmodule.name
                    
                    if tmodule:
                        for function in tmodule.defines:
                            if function.name == call.name:
                                call.function = function
                                #print "Matched call:",call,"in Module:",module.name,"to function:",function.name,"in module:",tmodule.name
                                matched = True
                                break    
                
                #continue with a full search for those without context or when we didn't find anything :(
                if not call.context or not matched:
                    #now, brute force everywhere and count matches
                    matches = self.functions.get(call.name, [])
                    
                    #check results, if there is only one match, we know were to look
                    if len(matches) == 1:
                        tmodule = matches[0].module
                        #print "Matched call:",call,"in Module:",module.name,"to unique function:",matches[0].name,"in module:",tmodule.name
                        call.function = matches[0]
                        matched = True
                    
                    else:
                        #Not an unique match, if there is a match in the same module we'll use that one, otherwise, there is nothing we can do
                        for f in matches:
                            if f.module is module:
                                #print "Matched call:",call,"in Module:",module.name,"to local function:",f,"in module:",f.module.name
                                call.function = f
                                matched = True
                                break
                            
                if not matched:
                    #print "There was no way to match the call:",call,"in module:",module.name,"found:",len(matches)
                    for match in matches:
                        match.ambiguous += 1
                    
                
        print "Done. Processed calls:",calls
        return True

if __name__ == '__main__':
    #target = "../test"
    target = "/Library/Python/2.7/site-packages/serial"
    db = "RiskRankTestSerial.sqlite"
    if os.path.exists(db):
        print "Removing old db:",db
        os.remove(db)
        
    shutil.copy("RiskRankNew.sqlite",db)
    
    c = Crawler(target, db)
    c.crawl()
    print "## DONE! ##"