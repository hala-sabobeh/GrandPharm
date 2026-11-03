import unittest
from contextlib import nullcontext
from unittest.mock import patch

import app as grandpharm


class FakeCursor:
    def __init__(self):
        self.result = None
        self.item_discount = None
        self.lastrowid = 15

    def execute(self, query, params=()):
        normalized = ' '.join(query.split())
        if normalized.startswith('SELECT CustomerID FROM SalesOrder'):
            self.result = {'CustomerID': 42}
        elif normalized.startswith('SELECT i.Coverage FROM Customer'):
            self.result = {'Coverage': 75}
        elif normalized.startswith('SELECT QuantityInStock FROM BranchInventory'):
            self.result = {'QuantityInStock': 10}
        elif normalized.startswith('SELECT Price FROM Product'):
            self.result = {'Price': 10}
        elif normalized.startswith('INSERT INTO OrderItem'):
            self.item_discount = params[4]

    def fetchone(self):
        result, self.result = self.result, None
        return result

    def fetchall(self):
        return []


class FakeConnection:
    def __init__(self):
        self.fake_cursor = FakeCursor()
        self.closed = False

    def cursor(self):
        return nullcontext(self.fake_cursor)

    def close(self):
        self.closed = True

    def commit(self):
        pass

    def rollback(self):
        pass


class AppBehaviorTests(unittest.TestCase):
    def test_manager_signup_requires_invitation_code(self):
        with grandpharm.app.test_client() as client:
            with patch.object(grandpharm, 'MANAGER_SIGNUP_CODE', ''), patch.object(grandpharm, 'db') as db:
                response = client.post('/signup', data={'role': 'manager'})

        self.assertEqual(response.status_code, 302)
        db.assert_not_called()

    def test_customer_cannot_read_another_customers_order_items(self):
        connection = FakeConnection()
        with grandpharm.app.test_client() as client:
            with client.session_transaction() as session:
                session.update(uid=7, role='customer', cid=7)
            with patch.object(grandpharm, 'db', return_value=connection):
                response = client.get('/api/orders/15/items')

        self.assertEqual(response.status_code, 403)
        self.assertTrue(connection.closed)

    def test_order_uses_insurance_coverage_from_database(self):
        connection = FakeConnection()
        with grandpharm.app.test_client() as client:
            with client.session_transaction() as session:
                session.update(uid=7, role='customer', cid=7)
            with patch.object(grandpharm, 'db', return_value=connection):
                response = client.post('/api/orders', json={
                    'items': [{'productID': 3, 'quantity': 2}],
                    'branchID': 1,
                    'paymentMethod': 'Cash',
                    'insuranceDiscount': 100,
                })

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()['success'])
        self.assertEqual(connection.fake_cursor.item_discount, 75.0)


if __name__ == '__main__':
    unittest.main()
