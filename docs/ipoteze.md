# Jurnalul ipotezelor

| Ipoteză | Stare |
|---|---|
| OD600 inițial (t0) este măsurat pentru fiecare godeu | Confirmat la proiectare; programul avertizează dacă t0 este identic într-un grup |
| Procentul este calculat pe godeu, apoi mediat | Decizie de proiectare |
| Blank-ul se scade și din OD600, și din t0 | Decizie de proiectare; lipsa lui cere o alegere explicită |
| Pragul minim pentru t0 − blank este 0,001 | Ales de noi; de revizuit pentru spectrofotometrul folosit |
| `experiment_id` definește unitatea biologică independentă | Decizie prudentă; culturile din același experiment nu cresc n biologic |
| La duplicate se exclud toate copiile | Nu se poate ști care valoare este corectă |
| SD este de eșantion (n−1) | Convenție standard |
| Când există mai multe experimente, SD este doar între experimente | Un grup cu un singur experiment nu primește bară de eroare |
| Dimensiunea implicită a figurii, 170 × 95 mm | De verificat cu cerințele revistei |
| ANOVA folosește mediile experimentelor, cu lumina și timpul ca măsurători repetate | Decizie prudentă: aceleași culturi sunt urmărite în timp |
| ANOVA se face pe ln(creștere %) | Decizie de proiectare: variația procentelor crește odată cu media |
| Minimum 3 experimente pentru ANOVA | Prag uzual, ales de noi; mai multe experimente dau concluzii mai sigure |
| Comparațiile planificate sunt fiecare lumină față de Dark, la fiecare timp, corectate Holm | De confirmat de cercetătoare |
| Independența experimentelor este declarată de utilizatoare | Programul nu o poate verifica din date |
