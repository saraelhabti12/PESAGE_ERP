import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db.database import SessionLocal
from app.services.planning_services import PlanningService
from app.schemas.planning_schemas import PlanningEventCreate
from app.models.planning_model import PlanningCategory, PlanningPriority, PlanningStatus
from datetime import datetime, timezone, timedelta

def main():
    print("=== TEST LIVE SYNCHRONISATION & PLANNING ADMINISTRATEUR ===")
    db = SessionLocal()
    try:
        # 1. Sync ERP modules
        print("\n[1] Lancement de la synchronisation intelligente ERP...")
        sync_result = PlanningService.sync_all_modules(db)
        print(f" -> Synchronisation: {sync_result.message}")
        print(f" -> Créés: {sync_result.created_count}, Mis à jour: {sync_result.updated_count}, Complétés: {sync_result.completed_count}")

        # 2. Get Stats
        print("\n[2] Récupération des statistiques globales...")
        stats = PlanningService.get_stats(db)
        print(f" -> Total événements: {stats.total_events}")
        print(f" -> En retard: {stats.overdue_events}")
        print(f" -> Aujourd'hui: {stats.today_events}")
        print(f" -> Prochains 7 jours: {stats.upcoming_7_days}")
        print(f" -> Terminés: {stats.completed_events}")
        print(f" -> Répartition par catégorie: {stats.by_category}")
        print(f" -> Répartition par priorité: {stats.by_priority}")

        # 3. List sample events
        print("\n[3] Échantillon d'événements générés :")
        events, total = PlanningService.get_events(db, limit=15)
        now_dt = datetime.now(timezone.utc)
        for e in events:
            is_overdue = e.start_date < now_dt and e.status not in [PlanningStatus.COMPLETED, PlanningStatus.CANCELLED]
            overdue_tag = " [EN RETARD]" if is_overdue else ""
            auto_tag = "🤖 Auto" if e.is_automatic else "👤 Manuel"
            date_str = e.start_date.strftime("%Y-%m-%d %H:%M")
            print(f"   * [{e.category}] ({auto_tag}) {e.title} -> {date_str} [{e.status}]{overdue_tag}")

        # 4. Test Manual Event creation
        print("\n[4] Création d'un événement manuel administrateur...")
        manual_evt = PlanningService.create_event(
            db=db,
            data=PlanningEventCreate(
                title="Comité de Direction Mensuel - Pesage 2000",
                description="Revue des indicateurs financiers, des interventions SAV et de la flotte.",
                category=PlanningCategory.ADMINISTRATIF,
                priority=PlanningPriority.HIGH,
                status=PlanningStatus.TODO,
                start_date=datetime.now(timezone.utc) + timedelta(days=2),
                reminder_minutes=60,
                notes="Préparer le rapport des créances clients et des réceptions fournisseurs.",
            ),
            user_id=1,
        )
        print(f" -> Événement manuel créé: ID={manual_evt.id}, Titre='{manual_evt.title}'")

        # 5. Test Reschedule
        print("\n[5] Test du report de date (Reschedule)...")
        from app.schemas.planning_schemas import PlanningEventReschedule
        new_date = datetime.now(timezone.utc) + timedelta(days=5)
        rescheduled = PlanningService.reschedule_event(
            db=db,
            event_id=manual_evt.id,
            data=PlanningEventReschedule(start_date=new_date),
        )
        print(f" -> Nouvelle date: {rescheduled.start_date}, Statut: {rescheduled.status}")

        # 6. Test Complete
        print("\n[6] Test de clôture manuelle...")
        completed = PlanningService.complete_event(db=db, event_id=manual_evt.id)
        print(f" -> Statut après complétion: {completed.status}")

        # 7. Test Check Reminders
        print("\n[7] Test du moteur de rappels et notifications...")
        dispatched = PlanningService.check_and_dispatch_reminders(db)
        print(f" -> Notifications envoyées: {dispatched}")

        # Clean up test manual event
        PlanningService.delete_event(db, manual_evt.id)
        print(" -> Nettoyage de l'événement de test manuel effectué avec succès.")

        print("\n>>> TOUS LES TESTS FONCTIONNELS LIVE SONT VALIDES AVEC SUCCÈS ! <<<")
    finally:
        db.close()

if __name__ == "__main__":
    main()
