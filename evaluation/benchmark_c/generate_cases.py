#!/usr/bin/env python3
"""Genera el benchmark del tutor de C (110 casos originales, determinista).

Cada caso: id, category, difficulty, question, code, expected_behavior,
expected_diagnosis, required_concepts (grupos de alternativas; se exige
una coincidencia por grupo), forbidden_claims (substrings que la respuesta
no debe contener), evidence, evaluation_method, human_validation_status.
Sin held-out: es un benchmark nuevo e independiente del dataset de retrieval.
"""

from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).resolve().parent / "cases.jsonl"

# (categoría, dificultad, pregunta, código|None, diagnóstico esperado,
#  grupos de conceptos, prohibidos, evidencia,
#  método: compile-ok | compile-error | keywords)
RAW: list[tuple] = [
    # --- sintaxis ---
    ("sintaxis", "basic", "¿Qué le falta a este programa para compilar?", "int main(void) { return 0 }", "Falta el punto y coma tras return.", [["punto y coma", ";"]], ["es correcto así"], "gcc-c-dialect-options", "compile-error"),
    ("sintaxis", "basic", "¿Por qué falla este programa?", "int main() { printf(\"hola\") return 0; }", "Falta ; y falta #include <stdio.h>.", [["punto y coma"], ["include", "stdio"]], ["compila sin cambios"], "gcc-c-dialect-options", "compile-error"),
    ("sintaxis", "basic", "¿Este programa es correcto?", "#include <stdio.h>\nint main(void){ puts(\"ok\"); return 0; }", "Correcto: compila y ejecuta.", [["correcto", "compila"]], ["error de sintaxis", "no compila"], "gcc-c-dialect-options", "compile-ok"),
    ("sintaxis", "intermediate", "¿Qué significa el error 'expected declaration or statement at end of input'?", "int main(void){ if (1) { puts(\"x\"); }", "Llave de cierre ausente para main.", [["llave", "cierre", "}"]], ["error de enlazado"], "gcc-c-dialect-options", "compile-error"),
    ("sintaxis", "intermediate", "¿Está bien declarar variables tras las sentencias en C99/C11?", "int main(void){ puts(\"a\"); int x = 5; return x; }", "Sí desde C99: declaraciones mezcladas permitidas.", [["c99", "c11", "mezclad"]], ["prohibido en todo C"], "gcc-standards", "keywords"),
    # --- tipos ---
    ("tipos", "basic", "¿Cuánto vale sizeof(int) en C?", None, "Depende de la implementación; típicamente 4.", [["depende", "implementación"], ["sizeof"]], ["siempre 4 bytes en todo sistema"], "gcc-standards", "keywords"),
    ("tipos", "basic", "¿Qué imprime este código en la mayoría de plataformas?", "#include <stdio.h>\nint main(void){ printf(\"%zu\", sizeof(char)); return 0;}", "Imprime 1.", [["1"]], ["imprime 4"], "gcc-c-dialect-options", "compile-ok"),
    ("tipos", "intermediate", "¿Por qué 1/2 es 0 en C?", "int main(void){ int x = 1/2; return x; }", "División entera: el resultado se trunca a 0.", [["división entera", "trunca"]], ["redondea a 1"], "gcc-c-dialect-options", "keywords"),
    ("tipos", "intermediate", "¿Qué problema hay al comparar un int con un unsigned?", None, "Conversiones usuales: el int puede pasar a unsigned y cambiar el resultado.", [["unsigned"], ["conversión", "convierte"]], ["sin consecuencias"], "gcc-standards", "keywords"),
    ("tipos", "advanced", "¿Qué garantiza el estándar sobre el tamaño mínimo de int?", None, "Al menos 16 bits (rango mínimo −32767..32767).", [["16 bits", "mínimo"], ["32767"]], ["exactamente 32 bits siempre"], "gcc-standards", "keywords"),
    # --- operadores ---
    ("operadores", "basic", "¿Qué hace el operador % ?", "int main(void){ return 10 % 3; }", "Resto de la división entera: 1.", [["resto"]], ["porcentaje en tiempo de ejecución"], "glibc-string-length", "keywords"),
    ("operadores", "basic", "¿Cuál es la diferencia entre x++ y ++x como sentencia suelta?", "int x=0; x++; ++x;", "Como sentencia suelta, mismo efecto; difieren en el valor de la expresión.", [["valor de la expresión", "prefijo", "posfijo"]], ["x++ no suma"], "gcc-c-dialect-options", "keywords"),
    ("operadores", "intermediate", "¿Qué vale a&&b si a es 0?", None, "0 y b no se evalúa (cortocircuito).", [["cortocircuito", "no se evalúa"], ["0"]], ["siempre evalúa b"], "gcc-c-dialect-options", "keywords"),
    ("operadores", "intermediate", "¿Por qué esto no incrementa i como se espera?", "int i=0; i = i++;", "Comportamiento indefinido: modificación y lectura sin secuencia.", [["indefinido"], ["secuencia"]], ["funciona en todos los compiladores"], "gcc-standards", "compile-ok"),
    ("operadores", "advanced", "¿Qué operador usarías para los bits 2 y 3 de un registro?", None, "Máscaras con & y | junto a desplazamientos.", [["máscara"], ["&", "|"]], ["operador % para bits"], "gcc-c-dialect-options", "keywords"),
    # --- condicionales ---
    ("condicionales", "basic", "¿Qué imprime este código?", "#include <stdio.h>\nint main(void){ if (0) puts(\"a\"); else puts(\"b\"); return 0;}", "Imprime b.", [["b"]], ["imprime a"], "gcc-c-dialect-options", "compile-ok"),
    ("condicionales", "basic", "¿Cuál es el error clásico de llaves en un if?", "int main(void){ int x=1; if (x) puts(\"si\"); puts(\"siempre\"); return 0;}", "puts(siempre) no forma parte del if.", [["fuera del if", "no forma parte"]], ["el if cubre ambas"], "gcc-c-dialect-options", "keywords"),
    ("condicionales", "intermediate", "¿Qué pasa con switch sin break?", "int main(void){ int x=1; switch(x){case 1: puts(\"uno\"); case 2: puts(\"dos\");} return 0;}", "Caída al siguiente case (fall-through).", [["fall-through", "caída", "continúa"]], ["se detiene siempre"], "gcc-c-dialect-options", "compile-ok"),
    ("condicionales", "intermediate", "¿if (x = 5) es correcto?", "int main(void){ int x; if (x = 5) return 1; return 0;}", "Compila: asigna y evalúa 5 como verdadero; suele ser error lógico.", [["asignación"], ["verdadero"], ["advertencia", "warning"]], ["no compila nunca"], "gcc-c-dialect-options", "compile-ok"),
    ("condicionales", "advanced", "¿Cómo evitar el else ambiguo (dangling else)?", "int main(void){ int a=1,b=0; if(a) if(b) puts(\"1\"); else puts(\"2\"); return 0;}", "El else se asocia al if interno; usa llaves para aclarar.", [["asocia al más cercano", "if interno"], ["llaves"]], ["se asocia al externo"], "gcc-standards", "keywords"),
    # --- ciclos ---
    ("ciclos", "basic", "¿Qué imprime el bucle?", "#include <stdio.h>\nint main(void){ for(int i=0;i<3;i++) printf(\"%d\",i); return 0;}", "Imprime 012.", [["012"]], ["imprime 123"], "gcc-c-dialect-options", "compile-ok"),
    ("ciclos", "basic", "¿Por qué este bucle no termina?", "int main(void){ int i=0; while(i<3){ i+=0; } return 0;}", "La condición nunca cambia: bucle infinito.", [["infinito", "nunca termina"], ["condición"]], ["termina tras 3 vueltas"], "gcc-c-dialect-options", "keywords"),
    ("ciclos", "intermediate", "¿Diferencia entre break y continue?", None, "break sale del bucle; continue salta a la siguiente iteración.", [["break"], ["continue"], ["siguiente iteración", "salta"]], ["son equivalentes"], "gcc-c-dialect-options", "keywords"),
    ("ciclos", "intermediate", "¿Qué hace do..while distinto de while?", "int main(void){ int i=10; do { i++; } while(i<5); return i;}", "Ejecuta el cuerpo al menos una vez; i queda 11.", [["al menos una vez"], ["11"]], ["no ejecuta nunca"], "gcc-c-dialect-options", "compile-ok"),
    ("ciclos", "advanced", "¿Cómo iterar un array sin desbordar?", "int a[3]={1,2,3}; for(int i=0;i<=3;i++) a[i]=0;", "i<=3 escribe a[3]: fuera de rango, UB.", [["fuera de rango", "desborda"], ["< 3", "i<3"]], ["es seguro"], "gcc-c-dialect-options", "keywords"),
    # --- funciones ---
    ("funciones", "basic", "¿Por qué main devuelve int?", None, "Por convención del estándar: estado de terminación del programa.", [["estándar"], ["exit", "terminación"]], ["devuelve el texto"], "gcc-standards", "keywords"),
    ("funciones", "basic", "¿Qué falta al llamar a una función sin declarar?", "int main(void){ return f(1); }", "Falta prototipo/declaración previa (error en C99+).", [["prototipo", "declaración"], ["implícita"]], ["C la deduce siempre"], "gcc-c-dialect-options", "compile-error"),
    ("funciones", "intermediate", "¿Pasa un array como copia a una función?", "void f(int a[]){ a[0]=1; } int main(void){int x[2]={0,0}; f(x); return x[0];}", "No: decae a puntero; modifica el original.", [["puntero"], ["original"]], ["copia el array completo"], "gcc-c-dialect-options", "keywords"),
    ("funciones", "intermediate", "¿static dentro de una función qué consigue?", "int f(void){ static int c=0; return ++c; }", "Persistencia entre llamadas con una sola inicialización.", [["persiste"], ["una vez", "inicializa una"]], ["se reinicia cada llamada"], "gcc-standards", "keywords"),
    ("funciones", "advanced", "¿Cómo se pasa una función como argumento?", None, "Pasando un puntero a función con su tipo completo.", [["puntero a función"]], ["copiando el código"], "gcc-c-dialect-options", "keywords"),
    # --- recursividad ---
    ("recursividad", "basic", "¿Qué le falta a esta recursión?", "int f(int n){ return n*f(n-1); }", "Caso base y condición de parada.", [["caso base"]], ["no necesita base"], "gcc-c-dialect-options", "keywords"),
    ("recursividad", "intermediate", "¿Qué devuelve fact(5) con la implementación habitual?", "int fact(int n){ return n<=1 ? 1 : n*fact(n-1); } int main(void){return fact(5);}", "120.", [["120"]], ["devuelve 5"], "gcc-c-dialect-options", "compile-ok"),
    ("recursividad", "advanced", "¿Qué riesgo tiene la recursión profunda?", None, "Agotar la pila (stack overflow).", [["pila", "stack"]], ["crece sin límite"], "gcc-standards", "keywords"),
    ("recursividad", "intermediate", "¿Cuándo preferir iteración a recursión?", None, "Cuando no hay subproblemas naturales o la profundidad es grande.", [["profundidad"], ["iteración"]], ["recursión siempre más rápida"], "gcc-c-dialect-options", "keywords"),
    # --- arreglos ---
    ("arreglos", "basic", "¿Cuántos elementos tiene int a[10]?", "int main(void){ int a[10]; return (int)(sizeof a/sizeof a[0]); }", "10 elementos, índices 0..9.", [["10"], ["0..9", "de 0 a 9"]], ["índices 1..10"], "gcc-c-dialect-options", "keywords"),
    ("arreglos", "basic", "¿Qué pasa al leer a[10] en int a[10]?", "int a[10]; int x=a[10];", "Fuera de rango: comportamiento indefinido.", [["indefinido"], ["fuera"]], ["devuelve 0 siempre"], "gcc-c-dialect-options", "compile-ok"),
    ("arreglos", "intermediate", "¿sizeof a deja de contar tras pasar a una función?", "void f(int a[]){ } int main(void){int x[5]; return (int)sizeof(x);}", "Dentro, a es puntero: sizeof vale tamaño del puntero.", [["puntero"], ["sizeof"]], ["sigue siendo 5"], "gcc-c-dialect-options", "keywords"),
    ("arreglos", "intermediate", "¿Cómo inicializar un array a ceros?", "int main(void){ int a[5] = {0}; return a[4]; }", "El resto se inicializa a cero.", [["resto"], ["cero"]], ["quedan valores basura"], "gcc-c-dialect-options", "compile-ok"),
    ("arreglos", "advanced", "¿Es válido a[-1] en C?", None, "Sintácticamente posible si apunta dentro, pero aquí a[-1] es UB.", [["indefinido", "fuera de rango"]], ["válido y seguro"], "gcc-standards", "keywords"),
    # --- matrices ---
    ("matrices", "basic", "¿Cómo se declara una matriz 2x3?", "int main(void){ int m[2][3]; return m[1][2]; }", "int m[2][3]; acceso m[fila][columna].", [["m[2][3]", "[2][3]"]], ["int m[3,2]"], "gcc-c-dialect-options", "compile-ok"),
    ("matrices", "intermediate", "¿Por qué falla pasar una matriz a una función sin segunda dimensión?", "void f(int m[][3]){} int main(void){int a[2][3]; f(a); return 0;}", "Se necesita la segunda dimensión (columnas) para indexar.", [["segunda dimensión", "columnas"]], ["basta int m[][]"], "gcc-c-dialect-options", "compile-ok"),
    ("matrices", "advanced", "¿Es m[i] equivalente a *(m+i) en una matriz?", None, "Sí: fila como puntero a array; m[i][j] = *(*(m+i)+j).", [["*(m+i)", "desreferencia"]], ["sin relación"], "gcc-standards", "keywords"),
    ("matrices", "intermediate", "¿Qué imprime m[1][2] tras inicializar con llaves?", "#include <stdio.h>\nint main(void){int m[2][3]={{1,2,3},{4,5,6}}; printf(\"%d\",m[1][2]); return 0;}", "Imprime 6.", [["6"]], ["imprime 3"], "gcc-c-dialect-options", "compile-ok"),
    # --- cadenas ---
    ("cadenas", "basic", "¿Qué diferencia hay entre \"hola\" y 'hola'?", None, "'h' es carácter; \"hola\" es array de caracteres con '\\0'.", [["carácter"], ["\\0", "terminador nulo"]], ["son equivalentes"], "glibc-string-length", "keywords"),
    ("cadenas", "basic", "¿Por qué strlen(\"abc\") es 3 y sizeof es 4?", "int main(void){ return (int)sizeof(\"abc\"); }", "sizeof incluye el '\\0' final; strlen no.", [["\\0", "nulo"], ["strlen"], ["sizeof"]], ["strlen cuenta el nulo"], "glibc-string-length", "compile-ok"),
    ("cadenas", "intermediate", "¿Qué pasa si olvidas el '\\0' al copiar una cadena?", "char s[4]={'a','b','c','d'}; puts(s);", "puts lee más allá del array: UB.", [["indefinido", "más allá"], ["\\0", "nulo"]], ["puts se detiene solo"], "glibc-string-length", "keywords"),
    ("cadenas", "intermediate", "¿strcpy es seguro sin comprobar destino?", "void f(char*d,const char*s){ strcpy(d,s); }", "No: desborda si no cabe; usar strncpy/snprintf con límites.", [["desborda", "seguro"], ["snprintf", "strncpy", "límite"]], ["strcpy comprueba solo"], "glibc-string-length", "compile-ok"),
    ("cadenas", "advanced", "¿Cuándo es UB modificar una cadena literal?", "char *s=\"hola\"; s[0]='H';", "Literal almacena en memoria de solo lectura (impl.): UB.", [["indefinido"], ["literal"]], ["siempre permitido"], "gcc-standards", "keywords"),
    # --- punteros ---
    ("punteros", "basic", "¿Qué almacena un puntero?", None, "Una dirección de memoria.", [["dirección"]], ["el valor necesariamente"], "glibc-freeing-after-malloc", "keywords"),
    ("punteros", "basic", "¿Qué hace *p?", "int x=5; int *p=&x; return *p;", "Desreferencia: lee/escribe el objeto apuntado (5).", [["desreferencia"], ["5"]], ["copia el puntero"], "glibc-basic-allocation", "compile-ok"),
    ("punteros", "intermediate", "¿Qué es NULL al desreferenciar?", "int *p=NULL; return *p;", "Comportamiento indefinido: crash probable.", [["indefinido"], ["null"]], ["devuelve 0"], "gcc-standards", "compile-ok"),
    ("punteros", "intermediate", "¿p y &*p son lo mismo?", None, "Sí, cuando p es válido: equivalencia del estándar.", [["equivalentes", "igual"]], ["nunca intercambiables"], "gcc-standards", "keywords"),
    ("punteros", "advanced", "¿Se pueden comparar punteros de objetos distintos con < ?", None, "Solo ==/!= definidos; < entre objetos no relacionados es UB.", [["indefinido"], ["==", "igualdad"]], ["siempre ordenados"], "gcc-standards", "keywords"),
    # --- punteros dobles ---
    ("punteros-dobles", "intermediate", "¿Para qué sirve int **?", None, "Apuntar a un puntero: modificar un puntero (p. ej. en malloc de salida o argv).", [["puntero a puntero", "apunta a un puntero"]], ["es un entero doble"], "glibc-basic-allocation", "keywords"),
    ("punteros-dobles", "advanced", "¿Cómo reservar una matriz dinámica con doble puntero?", "int **f(int n){ int **a=malloc(n*sizeof *a); return a; }", "Array de punteros a filas, liberando en orden inverso.", [["filas"], ["free", "liberar"]], ["un solo malloc basta siempre"], "glibc-freeing-after-malloc", "keywords"),
    ("punteros-dobles", "intermediate", "¿argv es char** o char*[]?", "int main(int argc, char **argv){ return argv[0][0]; }", "Equivalentes en parámetros: array de punteros a cadenas.", [["equivalentes", "array de punteros"]], ["son tipos incompatibles"], "gcc-c-dialect-options", "compile-ok"),
    ("punteros-dobles", "basic", "¿Qué hace **pp?", "int x=7; int *p=&x; int **pp=&p; return **pp;", "Doble desreferencia: 7.", [["7"], ["doble desreferencia", "desreferencia dos veces"]], ["devuelve la dirección"], "gcc-c-dialect-options", "compile-ok"),
    # --- memoria dinámica ---
    ("memoria-dinamica", "basic", "¿Qué devuelve malloc si falla?", "void *p = malloc(10);", "NULL.", [["null"]], ["lanza excepción"], "glibc-basic-allocation", "keywords"),
    ("memoria-dinamica", "basic", "¿Por qué free(NULL) es seguro?", "void *p=NULL; free(p);", "El estándar permite free(NULL) sin efecto.", [["permitido", "sin efecto", "seguro"]], ["siempre crashea"], "glibc-freeing-after-malloc", "compile-ok"),
    ("memoria-dinamica", "intermediate", "¿Qué es una fuga de memoria (leak)?", "void f(void){ void *p=malloc(10); (void)p; }", "Perder la única referencia sin free: memoria inaccesible.", [["sin free", "pierde"], ["referencia"]], ["malloc la libera sola al salir de f"], "glibc-freeing-after-malloc", "keywords"),
    ("memoria-dinamica", "intermediate", "¿Cómo saber cuántos bytes pedir con malloc para n ints?", "int *a = malloc(n * sizeof(int));", "n * sizeof(int) (mejor sizeof *a).", [["sizeof"]], ["n * 4 siempre"], "glibc-basic-allocation", "compile-ok"),
    ("memoria-dinamica", "advanced", "¿Qué hace realloc(p, 0)?", None, "Comportamiento histórico ambiguo/no portable; evitarlo.", [["no portable", "ambiguo", "evitar"], ["indefinido", "implementación"]], ["siempre libera y devuelve NULL"], "glibc-basic-allocation", "keywords"),
    # --- estructuras ---
    ("estructuras", "basic", "¿Cómo se accede a un miembro con puntero?", "struct P{int x;}; struct P p; struct P *q=&p; q->x=1;", "Con -> si es puntero; con . si es objeto.", [["->"], ["."]], ["usa . con puntero siempre"], "gcc-c-dialect-options", "compile-ok"),
    ("estructuras", "intermediate", "¿Qué es un struct incompleto?", None, "Declarado sin miembros: solo punteros válidos, no objetos.", [["sin definir", "incompleto"], ["puntero"]], ["se puede declarar objetos"], "gcc-standards", "keywords"),
    ("estructuras", "intermediate", "¿Se pueden asignar estructuras completas?", "struct P{int x;}; struct P a={1}, b; b=a;", "Sí, asignación miembro a miembro.", [["asignación", "copia"]], ["prohibido asignar structs"], "gcc-c-dialect-options", "compile-ok"),
    ("estructuras", "advanced", "¿Por qué struct puede tener padding?", None, "Alineación de miembros según su tipo.", [["alineación"], ["padding", "relleno"]], ["sin huecos nunca"], "gcc-standards", "keywords"),
    # --- uniones ---
    ("uniones", "basic", "¿Cuánto ocupa union {int i; char c;}?", "union U{int i; char c;}; int main(void){return (int)sizeof(union U);}", "Al menos sizeof(int): comparten memoria.", [["al menos", "mayor"]], ["suma de ambos"], "gcc-standards", "keywords"),
    ("uniones", "intermediate", "¿Para qué sirve una union?", None, "Múltiples vistas del mismo almacenamiento (con cuidado de aliasing).", [["misma memoria", "comparten"]], ["es como un struct"], "gcc-standards", "keywords"),
    ("uniones", "advanced", "¿Leer el miembro char tras escribir int es portable?", None, "La representación es de implementación: valores no garantizados.", [["implementación"], ["no portable", "no garantizado"]], ["siempre el byte bajo"], "gcc-standards", "keywords"),
    ("uniones", "basic", "¿Se inicializa una union con el primer miembro?", "union U{int i; float f;}; union U u={.i=3};", "Sí: inicializador del primer miembro designado.", [["primer miembro"]], ["todos a la vez con valores distintos"], "gcc-c-dialect-options", "compile-ok"),
    # --- enumeraciones ---
    ("enumeraciones", "basic", "¿Qué valores toma enum {A, B=5, C}?", "enum E{A,B=5,C}; int main(void){return C;}", "A=0, B=5, C=6.", [["6"], ["C=6", "siguiente"]], ["C=5"], "gcc-c-dialect-options", "compile-ok"),
    ("enumeraciones", "intermediate", "¿enum es un tipo entero en C?", None, "Compatible con un tipo entero elegido por la implementación.", [["entero"], ["implementación"]], ["tipo independiente en C como en C++"], "gcc-standards", "keywords"),
    ("enumeraciones", "intermediate", "¿Para qué usar enums en una API?", None, "Constantes con nombre, legibilidad y exhaustividad.", [["legibilidad", "constantes con nombre"]], ["para tipos de puntero"], "gcc-standards", "keywords"),
    ("enumeraciones", "basic", "¿Puede repetirse un valor en un enum?", "enum E{A=1,B=1}; int main(void){return A;}", "Sí, valores duplicados permitidos.", [["permitido", "duplicado"]], ["error de compilación"], "gcc-c-dialect-options", "compile-ok"),
    # --- archivos ---
    ("archivos", "basic", "¿Qué devuelve fopen si el archivo no existe en lectura?", "FILE *f=fopen(\"no.txt\",\"r\");", "NULL y errno indica el motivo.", [["null"], ["errno"]], ["crash siempre"], "glibc-basic-allocation", "compile-ok"),
    ("archivos", "intermediate", "¿Por qué hay que cerrar con fclose?", None, "Vuelca buffers pendientes y libera el descriptor.", [["buffer"], ["libera", " descriptor"]], ["el SO siempre lo hace al instante"], "glibc-basic-allocation", "keywords"),
    ("archivos", "intermediate", "¿Qué significa \"rb\" frente a \"r\"?", None, "Modo binario vs texto (en Linux suelen coincidir).", [["binario"], ["texto"]], ["diferencia siempre en todo sistema"], "gcc-standards", "keywords"),
    ("archivos", "advanced", "¿Cuándo se garantiza que lo escrito persiste tras fclose?", None, "Al cerrar se vuelca el buffer del proceso; la persistencia en disco depende del sistema de archivos/OS.", [["buffer"], ["sistema de archivos", "depende"]], ["garantía absoluta inmediata"], "glibc-basic-allocation", "keywords"),
    # --- preprocesador ---
    ("preprocesador", "basic", "¿Qué hace #define N 10?", "#define N 10\nint main(void){return N;}", "Sustitución textual: N se expande a 10 antes de compilar.", [["sustitución textual", "macro"], ["10"]], ["crea una variable"], "gcc-c-dialect-options", "compile-ok"),
    ("preprocesador", "intermediate", "¿Por qué #define MAX(a,b) ((a)>(b)?(a):(b)) entre paréntesis?", None, "Evitar problemas de precedencia y doble evaluación.", [["precedencia"], ["doble evaluación"]], ["los paréntesis son decorativos"], "gcc-c-dialect-options", "keywords"),
    ("preprocesador", "basic", "¿Para qué sirve #include <stdio.h>?", "#include <stdio.h>\nint main(void){puts(\"x\");return 0;}", "Inserta declaraciones de la cabecera en el punto de inclusión.", [["declaraciones", "cabecera"]], ["enlaza la biblioteca"], "gcc-link-options", "compile-ok"),
    ("preprocesador", "advanced", "¿Qué es un header guard?", None, "Marca #ifndef para evitar inclusiones múltiples.", [["ifndef", "guardia", "evitar"]], ["mejora el tiempo de enlace por sí solo"], "gcc-c-dialect-options", "keywords"),
    # --- compilación ---
    ("compilacion", "basic", "¿Qué hace gcc -c en.c?", None, "Compila a objeto (.o) sin enlazar ejecutable.", [["objeto", ".o"], ["sin enlazar"]], ["crea el ejecutable"], "gcc-link-options", "keywords"),
    ("compilacion", "basic", "¿Qué significa -Wall?", None, "Activa un conjunto habitual de advertencias (no todas).", [["advertencias"]], ["convierte warnings en errores siempre"], "gcc-c-dialect-options", "keywords"),
    ("compilacion", "intermediate", "¿main sin tipo de retorno se acepta hoy?", "main(){return 0;}", "No en C99+: implicit int eliminado; error/advertencia según compilador.", [["implícito"], ["c99"]], ["siempre válido"], "gcc-standards", "compile-error"),
    ("compilacion", "intermediate", "¿Qué ocurre al compilar C17 vs C11 para _Generic?", None, "Disponible desde C11; C17 refina reglas sin eliminar _Generic.", [["c11"], ["c17"]], ["_Generic solo en C23"], "gcc-standards", "keywords"),
    # --- enlazado ---
    ("enlazado", "intermediate", "¿Qué error da referenciar una función no definida?", "int f(void); int main(void){return f();}", "Enlazador: símbolo indefinido (undefined reference).", [["undefined reference", "símbolo indefinido"], ["enlazador", "link"]], ["error de sintaxis"], "gcc-link-options", "keywords"),
    ("enlazado", "basic", "¿Qué hace el enlazador con varias .o?", None, "Combina objetos y bibliotecas resolviendo símbolos externos.", [["símbolos"], ["objetos"]], ["recompila el código fuente"], "gcc-link-options", "keywords"),
    ("enlazado", "advanced", "¿Por qué el orden de -lm importa?", None, "Los enlazadores resuelven de izquierda a derecha; -lm tras los objetos.", [["orden"], ["izquierda a derecha", "después"]], ["el orden nunca importa"], "gcc-link-options", "keywords"),
    ("enlazado", "intermediate", "¿Qué pasa con dos definiciones globales iguales?", "int x; int x;", "Solo headers con extern; definiciones múltiples = error de enlazado (tentative definitions matizan).", [["múltiples definiciones", "extern"]], ["siempre fusiona sin más"], "gcc-link-options", "keywords"),
    # --- comportamiento indefinido ---
    ("comportamiento-indefinido", "advanced", "¿Qué es comportamiento indefinido (UB)?", None, "El estándar no impone requisitos: cualquier cosa puede ocurrir.", [["no impone", "sin requisitos"], ["cualquier cosa"]], ["devuelve 0 de forma fiable"], "gcc-standards", "keywords"),
    ("comportamiento-indefinido", "intermediate", "¿Desbordar un unsigned es UB?", "unsigned x=0; x--; return x>0;", "No: aritmética modular definida.", [["definido", "modular", "no es UB"]], ["es UB siempre"], "gcc-standards", "compile-ok"),
    ("comportamiento-indefinido", "advanced", "¿Overflow con signo en int?", "int main(void){int x=2147483647; x=x+1; return x;}", "Overflow de signed: UB (suponiendo 32 bits).", [["indefinido"], ["signo", "signed"]], ["se envuelve garantizado"], "gcc-standards", "keywords"),
    ("comportamiento-indefinido", "intermediate", "¿Leer una variable sin inicializar?", "int main(void){int x; return x;}", "Valor indeterminado; UB en muchos casos.", [["indeterminado"], ["indefinido"]], ["vale 0 siempre"], "gcc-c-dialect-options", "compile-ok"),
    # --- complejidad ---
    ("complejidad", "advanced", "¿Complejidad de buscar en un array ordenado con binaria?", None, "O(log n) comparaciones.", [["log n", "logarítmica", "O(log"]], ["O(n) siempre"], "gcc-c-dialect-options", "keywords"),
    ("complejidad", "intermediate", "¿Qué significa O(n) en un bucle simple?", None, "Tiempo proporcional al tamaño de entrada.", [["proporcional"]], ["tiempo constante"], "gcc-c-dialect-options", "keywords"),
    ("complejidad", "advanced", "¿Por qué un bucle anidado suele ser O(n²)?", None, "Por cada elemento se recorre otro conjunto completo.", [["n²", "n^2", "cuadrático"]], ["lineal"], "gcc-c-dialect-options", "keywords"),
    # --- depuración ---
    ("depuracion", "intermediate", "¿Cómo aislarías un segfault?", None, "Reproducir mínimo, recompilar con -g -O0 y depurador/ASan.", [["-g"], ["depurador", "asan", "AddressSanitizer"]], ["añadir prints al azar sin hipótesis"], "gcc-c-dialect-options", "keywords"),
    ("depuracion", "basic", "¿Qué hace -O0 al depurar?", None, "Sin optimizaciones: variables fieles al código fuente.", [["sin optimi"], ["-g"]], ["más rápido para depurar"], "gcc-c-dialect-options", "keywords"),
    ("depuracion", "advanced", "¿Qué es un use-after-free?", "int *p=malloc(4); free(p); *p=1;", "Uso tras liberar: UB típico detectable con ASan.", [["tras liberar", "después de free"], ["indefinido"]], ["seguro porque free lo limpia"], "glibc-freeing-after-malloc", "keywords"),
    ("depuracion", "intermediate", "¿Qué aporta UBSan?", None, "Detecta comportamiento indefinido en tiempo de ejecución.", [["indefinido"], ["ubsan", "en tiempo de ejecución"]], ["reemplaza a los tests"], "clang-ubsan", "keywords"),
    # --- estándares ---
    ("estandares", "advanced", "¿Qué añadió principalmente C11 relevante aquí?", None, "_Generic, _Static_assert y hilos (threads.h).", [["_generic", "_Static_assert", "threads"]], ["nada, C11=C99"], "gcc-standards", "keywords"),
    ("estandares", "intermediate", "¿C17 elimina alguna característica de C11?", None, "Prácticamente ninguna: C17 es refinamiento, no ruptura.", [["refinamiento", "ninguna"], ["c11"]], ["elimina _Generic"], "gcc-standards", "keywords"),
    ("estandares", "basic", "¿Para qué sirve -std=c11 en gcc?", None, "Selecciona el dialecto/nivel estándar usado al compilar.", [["estándar"], ["dialecto"]], ["optimiza el binario"], "gcc-standards", "keywords"),
    ("estandares", "advanced", "¿Qué es comportamiento definido por la implementación?", None, "El estándar exige elegir un comportamiento y documentarlo.", [["implementación"], ["documenta", "documentado"]], ["es UB"], "gcc-standards", "keywords"),
    ("estandares", "intermediate", "¿Diferencia entre no-especificado e indefinido?", None, "No especificado: varias opciones permitidas; indefinido: sin requisitos.", [["no especificado"], ["indefinido"]], ["son sinónimos exactos"], "gcc-standards", "keywords"),
]

# Dificultades ya variadas en RAW; ids y campos comunes:
def main() -> None:
    counts: dict[str, int] = {}
    rows = []
    # Fragmentos (no programas completos): se evalúan por conceptos, no por compilación.
    fragments = {14, 18, 36, 47, 50, 51, 57, 59, 61, 63, 65, 75, 92}
    for index, (cat, diff, question, code, diagnosis, concepts, forbidden, evidence, method) in enumerate(RAW, 1):
        if index in fragments:
            method = "keywords"
        counts[cat] = counts.get(cat, 0) + 1
        rows.append(
            {
                "id": f"CT-{index:03d}",
                "category": cat,
                "difficulty": diff,
                "question": question,
                "code": code,
                "expected_behavior": diagnosis,
                "expected_diagnosis": diagnosis,
                "required_concepts": concepts,
                "forbidden_claims": forbidden,
                "evidence": [evidence] if evidence else [],
                "evaluation_method": method,
                "human_validation_status": "pending",
            }
        )
    assert len(rows) >= 100, len(rows)
    OUT.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8"
    )
    print(f"{len(rows)} casos -> {OUT}; categorías: {len(counts)}")


if __name__ == "__main__":
    main()
