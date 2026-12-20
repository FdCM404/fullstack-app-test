import os
import sys
import unittest
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from config import app, db
from models import Contact, ContactAccess, Equipment, EquipmentChangeHistory, Maintenance
import main


class SGEIUseCaseTest(unittest.TestCase):
    def verbose(self, message):
        print(f"\n  [INFO] {message}")

    def assert_response_status(self, response, expected_status):
        payload = response.get_json(silent=True)
        self.verbose(
            f"Resposta HTTP: status={response.status_code}; "
            f"esperado={expected_status}; payload={payload}"
        )
        self.assertEqual(response.status_code, expected_status)

    def setUp(self):
        app.config.update(TESTING=True) 
        self.app_context = app.app_context()
        self.app_context.push()
        db.drop_all()
        db.create_all()
        self.client = app.test_client()
        self.verbose(
            f"Iniciando {self.id()} com base SQLite isolada em memoria."
        )

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.app_context.pop()
        self.verbose(f"Finalizado {self.id()}; dados isolados removidos.")


class AuthenticationTests(SGEIUseCaseTest):
    def test_register_creates_user_and_permissions(self):
        self.verbose("Auth - Enviando pedido de registo para a utilizadora Ana Silva.")
        response = self.client.post(
            "/register",
            json={
                "firstName": "Ana",
                "lastName": "Silva",
                "email": "ana@corp.pt",
                "password": "segura123",
                "role": "Network Engineer",
            },
        )

        self.assert_response_status(response, 201)
        contact = Contact.query.filter_by(email="ana@corp.pt").one()
        self.verbose(
            f"Utilizador criado: id={contact.id}, role={contact.role}, "
            f"permissoes={contact.access.permissions_list}"
        )
        self.assertEqual(contact.role, "Network Engineer")
        self.assertIsNotNone(contact.access)
        self.assertIn("MANAGE_EQUIPMENT", contact.access.permissions_list)

    def test_register_rejects_duplicate_email(self):
        self.verbose("Auth - Criando o utilizador original antes de testar o email duplicado.")
        contact = Contact(
            first_name="Ana",
            last_name="Silva",
            email="ana@corp.pt",
            password="segura123",
            role="IT Technician",
            is_admin=0,
        )
        db.session.add(contact)
        db.session.commit()

        self.verbose("Auth - Tentando registar uma segunda pessoa com o mesmo email.")
        response = self.client.post(
            "/register",
            json={
                "firstName": "Outra",
                "lastName": "Pessoa",
                "email": "ana@corp.pt",
                "password": "outra123",
                "role": "IT Technician",
            },
        )

        self.assert_response_status(response, 400)
        self.verbose("Confirmando que o registro duplicado nao criou outro utilizador.")
        self.assertEqual(Contact.query.filter_by(email="ana@corp.pt").count(), 1)

    def test_login_succeeds_with_valid_credentials(self):
        self.verbose("Auth - Preparando um administrador valido para o login.")
        contact = Contact(
            first_name="Joao",
            last_name="Costa",
            email="joao@corp.pt",
            password="123456",
            role="Administrator",
            is_admin=1,
        )
        db.session.add(contact)
        db.session.flush()
        access = ContactAccess(contact_id=contact.id)
        access.permissions_list = ["VIEW_EQUIPMENT", "MANAGE_EQUIPMENT"]
        db.session.add(access)
        db.session.commit()

        self.verbose("Auth - Enviando credenciais validas para /login.")
        response = self.client.post(
            "/login",
            json={"email": "joao@corp.pt", "password": "123456"},
        )

        self.assert_response_status(response, 200)
        payload = response.get_json()
        self.verbose(
            f"Login devolveu utilizador={payload['user']['email']} "
            f"e permissoes={payload['user']['permissions']}."
        )
        self.assertEqual(payload["user"]["email"], "joao@corp.pt")
        self.assertIn("MANAGE_EQUIPMENT", payload["user"]["permissions"])

    def test_login_rejects_invalid_credentials(self):
        self.verbose("Auth - Tentando autenticar um utilizador inexistente.")
        response = self.client.post(
            "/login",
            json={"email": "inexistente@corp.pt", "password": "errada"},
        )

        self.assert_response_status(response, 401)
        self.assertIn("message", response.get_json())


class UC1EquipmentTests(SGEIUseCaseTest):
    def test_create_equipment_persists_valid_record(self):
        self.verbose("UC1 - Criando um SWITCH com dados validos.")
        response = self.client.post(
            "/create_equipment",
            json={
                "type": "SWITCH",
                "model": "Cisco CBS350",
                "serialNumber": "SW123456789",
                "equipmentState": "OPERATIONAL",
            },
        )

        self.assert_response_status(response, 201)
        equipment = Equipment.query.filter_by(serial_number="SW123456789").one()
        self.verbose(
            f"Equipamento persistido: id={equipment.id}, "
            f"modelo={equipment.model}, estado={equipment.equipment_state}"
        )
        self.assertEqual(equipment.type, "SWITCH")
        self.assertEqual(equipment.model, "Cisco CBS350")
        self.assertEqual(equipment.equipment_state, "OPERATIONAL")

    def test_create_equipment_rejects_short_serial_number(self):
        self.verbose("UC1 - Testando o minimo de 10 caracteres no serialNumber.")
        response = self.client.post(
            "/create_equipment",
            json={
                "type": "ROUTER",
                "model": "Test Router",
                "serialNumber": "RT123",
            },
        )

        self.assert_response_status(response, 400)
        self.verbose("Confirmando que nenhum equipamento foi criado.")
        self.assertEqual(Equipment.query.count(), 0)

    def test_create_equipment_rejects_missing_required_fields(self):
        response = self.client.post(
            "/create_equipment",
            json={"type": "SWITCH", "model": "Cisco CBS350"},
        )

        self.assert_response_status(response, 400)
        self.assertEqual(Equipment.query.count(), 0)

    def test_create_equipment_rejects_duplicate_serial_number(self):
        payload = {
            "type": "SERVER",
            "model": "PowerEdge R750",
            "serialNumber": "SRV20260001",
        }
        first_response = self.client.post("/create_equipment", json=payload)
        duplicate_response = self.client.post("/create_equipment", json=payload)

        self.assert_response_status(first_response, 201)
        self.assert_response_status(duplicate_response, 400)
        self.assertEqual(Equipment.query.count(), 1)

    def test_create_equipment_rejects_invalid_type(self):
        response = self.client.post(
            "/create_equipment",
            json={
                "type": "QUANTUM_ROUTER",
                "model": "Prototype",
                "serialNumber": "QR20260001",
            },
        )

        self.assert_response_status(response, 400)
        self.assertEqual(Equipment.query.count(), 0)


class EquipmentLifecycleTests(SGEIUseCaseTest):
    def test_list_equipment_excludes_archived_by_default(self):
        self.verbose("Equipment - Inserindo um equipamento ativo e um equipamento arquivado.")
        db.session.add_all(
            [
                Equipment(
                    type="SERVER",
                    model="Active Server",
                    serial_number="SRV00000001",
                    equipment_state="OPERATIONAL",
                ),
                Equipment(
                    type="SERVER",
                    model="Archived Server",
                    serial_number="SRV00000002",
                    equipment_state="ARCHIVED",
                ),
            ]
        )
        db.session.commit()

        self.verbose("Equipment - Consultando /equipment sem includeArchived=true.")
        response = self.client.get("/equipment")

        self.assert_response_status(response, 200)
        equipment = response.get_json()["equipment"]
        self.verbose(
            f"Equipamentos visiveis na listagem: "
            f"{[item['model'] for item in equipment]}"
        )
        self.assertEqual(len(equipment), 1)
        self.assertEqual(equipment[0]["model"], "Active Server")

    def test_update_equipment_records_change_history(self):
        self.verbose("Equipment - Criando um firewall para verificar o historico de alteracoes.")
        equipment = Equipment(
            type="FIREWALL",
            model="Old Firewall",
            serial_number="FW123456789",
            equipment_state="OPERATIONAL",
        )
        db.session.add(equipment)
        db.session.commit()

        self.verbose("Equipment - Alterando modelo e estado do equipamento.")
        response = self.client.patch(
            f"/update_equipment/{equipment.id}",
            json={
                "model": "New Firewall",
                "equipmentState": "UNDER_MAINTENANCE",
            },
        )

        self.assert_response_status(response, 200)
        db.session.refresh(equipment)
        self.verbose(
            f"Estado apos atualizacao: modelo={equipment.model}, "
            f"estado={equipment.equipment_state}"
        )
        self.assertEqual(equipment.model, "New Firewall")
        self.assertEqual(equipment.equipment_state, "UNDER_MAINTENANCE")
        change = EquipmentChangeHistory.query.filter_by(
            equipment_id=equipment.id,
            field_name="model",
        ).one()
        self.verbose(
            f"Historico criado: '{change.previous_value}' -> '{change.new_value}'"
        )
        self.assertEqual(change.previous_value, "Old Firewall")
        self.assertEqual(change.new_value, "New Firewall")

    def test_delete_equipment_requires_confirmation_when_unused(self):
        self.verbose("Equipment - Criando um SWITCH sem manutencoes ou historico associado.")
        equipment = Equipment(
            type="SWITCH",
            model="Unused Switch",
            serial_number="SW987654321",
            equipment_state="OPERATIONAL",
        )
        db.session.add(equipment)
        db.session.commit()
        equipment_id = equipment.id

        self.verbose("Equipment - Primeira tentativa de eliminacao, sem confirmacao.")
        first_response = self.client.delete(f"/delete_equipment/{equipment_id}")
        self.assert_response_status(first_response, 409)
        self.assertTrue(first_response.get_json()["requiresConfirmation"])

        self.verbose("Equipment - Segunda tentativa com confirmed=true.")
        confirmed_response = self.client.delete(
            f"/delete_equipment/{equipment_id}?confirmed=true"
        )
        self.assert_response_status(confirmed_response, 200)
        self.verbose("Confirmando que o equipamento foi removido da base em memoria.")
        self.assertIsNone(db.session.get(Equipment, equipment_id))

    def test_delete_equipment_with_maintenance_requires_archive(self):
        equipment_response = self.client.post(
            "/create_equipment",
            json={
                "type": "ROUTER",
                "model": "MikroTik",
                "serialNumber": "RT20260001",
            },
        )
        maintenance_response = self.client.post(
            "/create_maintenance",
            json={
                "equipmentId": 1,
                "date": "2026-12-01",
                "description": "Atualizacao firmware",
                "maintenanceType": "SOFTWARE_UPDATE",
            },
        )

        self.assert_response_status(equipment_response, 201)
        self.assert_response_status(maintenance_response, 201)
        response = self.client.delete("/delete_equipment/1")

        self.assert_response_status(response, 409)
        self.assertTrue(response.get_json()["requiresArchive"])


class UC5MaintenanceTests(SGEIUseCaseTest):
    def create_operational_equipment(self):
        response = self.client.post(
            "/create_equipment",
            json={
                "type": "FIREWALL",
                "model": "FortiGate 100F",
                "serialNumber": "FW20260001",
            },
        )
        self.assert_response_status(response, 201)

    def test_create_maintenance_persists_valid_record(self):
        self.create_operational_equipment()
        response = self.client.post(
            "/create_maintenance",
            json={
                "equipmentId": 1,
                "date": "2026-12-01",
                "description": "Inspecao preventiva anual",
                "maintenanceType": "PREVENTIVE",
            },
        )

        self.assert_response_status(response, 201)
        maintenance = Maintenance.query.one()
        self.assertEqual(maintenance.equipment_id, 1)
        self.assertEqual(maintenance.maintenance_type, "PREVENTIVE")

    def test_create_maintenance_rejects_missing_required_fields(self):
        response = self.client.post(
            "/create_maintenance",
            json={"equipmentId": 1, "date": "2026-12-01"},
        )

        self.assert_response_status(response, 400)
        self.assertEqual(Maintenance.query.count(), 0)

    def test_create_maintenance_rejects_unknown_equipment(self):
        response = self.client.post(
            "/create_maintenance",
            json={
                "equipmentId": 9999,
                "date": "2026-12-01",
                "description": "Teste",
                "maintenanceType": "INSPECTION",
            },
        )

        self.assert_response_status(response, 404)
        self.assertEqual(Maintenance.query.count(), 0)

    def test_create_maintenance_is_blocked_under_maintenance(self):
        response = self.client.post(
            "/create_equipment",
            json={
                "type": "SERVER",
                "model": "ProLiant",
                "serialNumber": "SRV20260002",
                "equipmentState": "UNDER_MAINTENANCE",
            },
        )
        self.assert_response_status(response, 201)

        response = self.client.post(
            "/create_maintenance",
            json={
                "equipmentId": 1,
                "date": "2026-12-01",
                "description": "Tentativa bloqueada",
                "maintenanceType": "CORRECTIVE",
            },
        )

        self.assert_response_status(response, 400)
        self.assertEqual(Maintenance.query.count(), 0)

    def test_create_maintenance_is_blocked_for_archived_equipment(self):
        response = self.client.post(
            "/create_equipment",
            json={
                "type": "SWITCH",
                "model": "Aruba 2930F",
                "serialNumber": "SW20260002",
                "equipmentState": "ARCHIVED",
            },
        )
        self.assert_response_status(response, 201)

        response = self.client.post(
            "/create_maintenance",
            json={
                "equipmentId": 1,
                "date": "2026-12-01",
                "description": "Ativo arquivado",
                "maintenanceType": "INSPECTION",
            },
        )

        self.assert_response_status(response, 400)
        self.assertEqual(Maintenance.query.count(), 0)

    def test_create_maintenance_rejects_invalid_type(self):
        self.create_operational_equipment()
        response = self.client.post(
            "/create_maintenance",
            json={
                "equipmentId": 1,
                "date": "2026-12-01",
                "description": "Tipo inválido",
                "maintenanceType": "EMERGENCY",
            },
        )

        self.assert_response_status(response, 400)
        self.assertEqual(Maintenance.query.count(), 0)

    def test_create_maintenance_rejects_invalid_date(self):
        self.create_operational_equipment()
        response = self.client.post(
            "/create_maintenance",
            json={
                "equipmentId": 1,
                "date": "01-12-2026",
                "description": "Data inválida",
                "maintenanceType": "PREVENTIVE",
            },
        )

        self.assert_response_status(response, 400)
        self.assertEqual(Maintenance.query.count(), 0)


TEST_OPTIONS = [
    ("AUTH-01", "test_register_creates_user_and_permissions", AuthenticationTests),
    ("AUTH-02", "test_register_rejects_duplicate_email", AuthenticationTests),
    ("AUTH-03", "test_login_succeeds_with_valid_credentials", AuthenticationTests),
    ("AUTH-04", "test_login_rejects_invalid_credentials", AuthenticationTests),
    ("UC1-01", "test_create_equipment_persists_valid_record", UC1EquipmentTests),
    ("UC1-02", "test_create_equipment_rejects_short_serial_number", UC1EquipmentTests),
    ("UC1-03", "test_create_equipment_rejects_missing_required_fields", UC1EquipmentTests),
    ("UC1-04", "test_create_equipment_rejects_duplicate_serial_number", UC1EquipmentTests),
    ("UC1-05", "test_create_equipment_rejects_invalid_type", UC1EquipmentTests),
    ("EQ-01", "test_list_equipment_excludes_archived_by_default", EquipmentLifecycleTests),
    ("EQ-02", "test_update_equipment_records_change_history", EquipmentLifecycleTests),
    ("EQ-03", "test_delete_equipment_requires_confirmation_when_unused", EquipmentLifecycleTests),
    ("EQ-04", "test_delete_equipment_with_maintenance_requires_archive", EquipmentLifecycleTests),
    ("UC5-01", "test_create_maintenance_persists_valid_record", UC5MaintenanceTests),
    ("UC5-02", "test_create_maintenance_rejects_missing_required_fields", UC5MaintenanceTests),
    ("UC5-03", "test_create_maintenance_rejects_unknown_equipment", UC5MaintenanceTests),
    ("UC5-04", "test_create_maintenance_is_blocked_under_maintenance", UC5MaintenanceTests),
    ("UC5-05", "test_create_maintenance_is_blocked_for_archived_equipment", UC5MaintenanceTests),
    ("UC5-06", "test_create_maintenance_rejects_invalid_type", UC5MaintenanceTests),
    ("UC5-07", "test_create_maintenance_rejects_invalid_date", UC5MaintenanceTests),
]


def show_test_menu():
    print("\n" + "=" * 72)
    print("SUITE AUTOMATIZADA SGEI - SELECAO DE TESTES")
    print("=" * 72)
    print("  1. Executar todos os testes")
    print("  2. Executar todos os testes auxiliares de autenticacao")
    print("  3. Executar todos os testes UC1 - Registar equipamento")
    print("  4. Executar todos os testes UC5 - Registar manutencao")
    print("  5. Executar testes auxiliares do ciclo de vida do equipamento")
    print("-" * 72)
    for index, (test_id, method_name, test_class) in enumerate(TEST_OPTIONS, start=6):
        description = getattr(test_class, method_name).__doc__
        print(f"  {index}. {test_id} - {method_name}")
        if description:
            print(f"      {description.strip()}")
    print("  0. Sair")
    print("=" * 72)


def build_selected_suite(choice):
    loader = unittest.TestLoader()
    if choice == "1":
        suite = unittest.TestSuite()
        for test_class in (
            AuthenticationTests,
            UC1EquipmentTests,
            EquipmentLifecycleTests,
            UC5MaintenanceTests,
        ):
            suite.addTests(loader.loadTestsFromTestCase(test_class))
        return suite
    if choice == "2":
        return loader.loadTestsFromTestCase(AuthenticationTests)
    if choice == "3":
        return loader.loadTestsFromTestCase(UC1EquipmentTests)
    if choice == "4":
        return loader.loadTestsFromTestCase(UC5MaintenanceTests)
    if choice == "5":
        return loader.loadTestsFromTestCase(EquipmentLifecycleTests)
    if choice == "0":
        return None

    try:
        individual_index = int(choice) - 6
    except ValueError:
        return "invalid"
    if 0 <= individual_index < len(TEST_OPTIONS):
        uc_code, method_name, test_class = TEST_OPTIONS[individual_index]
        suite = unittest.TestSuite()
        suite.addTest(test_class(method_name))
        return suite
    return "invalid"


def main_menu():
    show_test_menu()
    choice = input("\nEscolha uma opcao: ").strip()

    if choice == "0":
        print("\nExecucao cancelada pelo utilizador.")
        return 0

    suite = build_selected_suite(choice)
    if suite == "invalid":
        print(f"\nOpcao invalida: '{choice}'. Escolha um numero apresentado no menu.")
        return 2
    if suite is None:
        print("\nNenhum teste selecionado.")
        return 0

    print("\nIniciando a execucao selecionada...")
    print("Base de dados: sqlite:///:memory:")
    print("Cliente HTTP: app.test_client()")
    print("-" * 72)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    print("-" * 72)
    print(
        f"Resumo: executados={result.testsRun}, "
        f"falhas={len(result.failures)}, "
        f"erros={len(result.errors)}, "
        f"ignorados={len(result.skipped)}"
    )
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main_menu())
