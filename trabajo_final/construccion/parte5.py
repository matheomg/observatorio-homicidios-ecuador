M(r'''
## 9. Discusión y conclusiones

**Respuesta a la pregunta de investigación.**

1. **Anticipar el régimen alto es posible, pero una regla de persistencia ya hace casi todo.** En 2023-2024, con el objetivo pre-especificado, los modelos alcanzan un AUC de 0,96, una exactitud de 0,85 a 0,89 y un F1 de 0,88 a 0,90; la persistencia (el régimen de este año se repite) logra una exactitud de 0,91 y un F1 de 0,92. Los modelos mejoran las probabilidades (Brier de 0,071 a 0,078 frente a 0,088) pero esa mejora no se distingue de cero con intervalos del 95 %. Con un objetivo sin traslape con el año actual, los modelos sí superan claramente a la persistencia en probabilidades (Brier de 0,13 a 0,16 frente a 0,21; AUC de 0,90 a 0,91 frente a 0,79) e igualan su F1 (0,80).
2. **La información de los vecinos no mejora la predicción** más allá de la historia del cantón y del nivel nacional (ΔBrier de −0,0003 con boosting, intervalo −0,004 a 0,003). El nivel nacional sí ayuda al boosting (−0,006).
3. **Para predecir la tasa del año siguiente**, un modelo lineal con las tasas en logaritmo y sin el nivel nacional (R² 0,62) iguala o supera a los árboles (0,59) y a la media móvil (0,58); ninguno mejora el error medio en tasa de la persistencia.
4. **Los puntos calientes son estables y modestamente útiles:** las zonas de DBSCAN de 2024 contienen el 49 % de los homicidios de 2025, 5,0 puntos porcentuales más que las celdas más densas de igual área.

**Interpretación desde las ciencias sociales.** La violencia homicida de un cantón es muy persistente: lo mejor que se sabe sobre el año siguiente es lo que ocurrió este año. La concentración es alta (los diez cantones con más homicidios reúnen entre 48 % y 61 % del total, con un Gini de 0,84 en 2025) y el agrupamiento espacial existe y aumentó (I de Moran de 0,13 en 2016 a 0,53 en 2025). Pero ese agrupamiento no agrega capacidad predictiva, lo que es coherente con un choque común o una persistencia compartida entre vecinos y **no distingue** un contagio secuencial, que es la pregunta que dejó abierta el análisis exploratorio previo.

**Contraste con la literatura.** Guevara Rosero et al. (2026) encuentran dependencia espacial del crimen en Ecuador con indicadores locales y un modelo de rezago espacial hasta 2021; los resultados de este trabajo coinciden en que la asociación espacial es fuerte y creciente, y añaden que, para predecir, no mejora lo que ya dice la historia del cantón. Cohen y Tita (1999) distinguen la difusión de un efecto común con diseños que ordenan los eventos en el tiempo; la ablación de este trabajo no es ese diseño y no la sustituye. Chainey et al. (2008) muestran que los mapas de puntos calientes anticipan una parte importante del delito futuro; aquí la ventaja sobre una referencia de igual área existe, pero es de 5 puntos porcentuales.

**Implicaciones para la toma de decisiones.** (i) Un sistema de alerta puede basarse en reglas simples y transparentes (la tasa reciente y su media de tres años) con poca pérdida de exactitud, lo que facilita auditarlo. (ii) Los modelos complejos se justifican por entregar probabilidades y un orden de prioridad mejores que una regla binaria, no por decidir mejor «alto o bajo». (iii) Los puntos calientes de un año son una referencia razonable para el siguiente, con la salvedad de que más de la mitad de los hechos cae fuera de ellos. (iv) Nada de esto sirve para evaluar políticas: no hay identificación causal.

**Limitaciones.** (i) Solo dos años de prueba (2023-2024) y un cambio fuerte de entorno: el 57 % de los cantones está en régimen alto, frente al 23 % del entrenamiento (2016-2021) y al 52 % de 2022. (ii) El umbral de 10 por 100.000 es una convención; la sensibilidad (sección 6.3) no cambia la conclusión, pero las diferencias de esa sección no tienen intervalos. (iii) El objetivo pre-especificado incluye el año actual y favorece a la persistencia; por eso se reporta también el objetivo sin traslape. (iv) El nivel nacional queda fuera del rango de entrenamiento y no se puede evaluar bien su aporte. (v) Los datos del panel y los eventos difieren en 2025 para Machala y La Troncal (36 y 37 casos) sin explicación verificada. (vi) El criterio del motivo cambió en 2020. (vii) Las coordenadas están redondeadas a unos 110 m y 3,4 % de los hechos no tiene coordenada válida. (viii) No se pudo probar XGBoost ni SHAP porque no están instalados en el entorno de ejecución; se usó un boosting de `scikit-learn` y la importancia por permutación. (ix) La clasificación con IA se hizo una sola vez, con una verificación cuya regla de contraste fue escrita por el mismo asistente. (x) Todo es asociación y predicción.

**Sesgos, riesgos éticos y representatividad.** El registro describe muertes de personas y puede contener errores de clasificación del motivo, del lugar o de la hora, y un subregistro que no se puede medir. Clasificar a un cantón como «de régimen alto» tiene un riesgo de estigmatización territorial y puede orientar recursos en un círculo (más atención genera más registro). Los cantones pequeños tienen tasas inestables y se interpretan con más cautela. El extracto publicado carece de identificadores, de fechas exactas y de coordenadas precisas para reducir el riesgo de reidentificar a las víctimas, y no debe combinarse con otras fuentes con ese fin. Cualquier uso operativo de las alertas debería tener revisión humana y no sustituir el juicio de las autoridades locales.

**Líneas futuras.** (i) Más años de prueba, con una evaluación por origen móvil y trimestral. (ii) Modelos de conteo (Poisson o binomial negativa) por cantón y trimestre, que respetan la naturaleza de los datos. (iii) Variables socioeconómicas y de economía criminal (puertos, fronteras, minería) que hoy no están en el panel. (iv) Un diseño que ordene los eventos en el tiempo para distinguir contagio de choque común, por ejemplo con choques exógenos conocidos. (v) XGBoost y SHAP en un entorno donde estén disponibles, para comparar con los resultados de este cuaderno. (vi) Un análisis de decisión que ponga costos a los falsos positivos y negativos.

## Referencias

- Anselin, L. (1995). Local indicators of spatial association—LISA. *Geographical Analysis, 27*(2), 93-115. https://doi.org/10.1111/j.1538-4632.1995.tb00338.x
- Breiman, L. (2001). Random forests. *Machine Learning, 45*(1), 5-32.
- Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. *Monthly Weather Review, 78*(1), 1-3.
- Campello, R. J. G. B., Moulavi, D. y Sander, J. (2013). Density-based clustering based on hierarchical density estimates. En J. Pei et al. (Eds.), *Advances in Knowledge Discovery and Data Mining* (pp. 160-172). Springer.
- Chainey, S., Tompson, L. y Uhlig, S. (2008). The utility of hotspot mapping for predicting spatial patterns of crime. *Security Journal, 21*(1-2), 4-28.
- Cohen, J. (1960). A coefficient of agreement for nominal scales. *Educational and Psychological Measurement, 20*(1), 37-46.
- Cohen, J. y Tita, G. (1999). Diffusion in homicide: Exploring a general method for detecting spatial diffusion processes. *Journal of Quantitative Criminology, 15*(4), 451-493. https://doi.org/10.1023/A:1007596225550
- Comité Nacional de Límites Internos (CONALI). (2022). *Límite cantonal de Ecuador* [Datos geoespaciales].
- Ester, M., Kriegel, H.-P., Sander, J. y Xu, X. (1996). A density-based algorithm for discovering clusters in large spatial databases with noise. En *Proceedings of the Second International Conference on Knowledge Discovery and Data Mining* (pp. 226-231). AAAI Press.
- Friedman, J. H. (2001). Greedy function approximation: A gradient boosting machine. *The Annals of Statistics, 29*(5), 1189-1232.
- Guevara Rosero, C., Flores, M., Llumiquinga, M. y Tulcán, M. (2026). Spatial patterns of crime in Ecuador: Analyzing the impact of judicial systems and geographic elements. *Investigaciones Regionales - Journal of Regional Research, 64*(1), 149-173. https://doi.org/10.38191/iirr-jorr.25.001
- Instituto Nacional de Estadística y Censos (INEC). *Proyecciones de población por cantón* [Datos].
- Kaufman, S., Rosset, S., Perlich, C. y Stitelman, O. (2012). Leakage in data mining: Formulation, detection, and avoidance. *ACM Transactions on Knowledge Discovery from Data, 6*(4), Artículo 15.
- Ministerio del Interior de Ecuador. *Bases de datos abiertas de homicidios intencionales, 2014-2026* [Datos].
- Moran, P. A. P. (1950). Notes on continuous stochastic phenomena. *Biometrika, 37*(1-2), 17-23. https://doi.org/10.1093/biomet/37.1-2.17
- Pedregosa, F., Varoquaux, G., Gramfort, A., Michel, V., Thirion, B., Grisel, O., … Duchesnay, É. (2011). Scikit-learn: Machine learning in Python. *Journal of Machine Learning Research, 12*, 2825-2830.
- Rousseeuw, P. J. (1987). Silhouettes: A graphical aid to the interpretation and validation of cluster analysis. *Journal of Computational and Applied Mathematics, 20*, 53-65.
''')

C(r'''
json.dump(RESUMEN, open(SAL / "resumen.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
print("Resumen guardado en salidas/resumen.json")
''')
