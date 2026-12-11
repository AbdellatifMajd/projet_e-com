<?php

namespace Tests\Feature\SecurityAudit;

use App\Models\Address;
use App\Models\Order;
use App\Models\Product;
use App\Models\Product3D;
use App\Models\User;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Tests\TestCase;

/**
 * Tests d'audit (phase 1) : ils décrivent le comportement SÉCURISÉ attendu.
 * Sur la branche develop actuelle, ils échouent : chaque échec prouve une faille.
 * Ils deviendront la suite de non-régression de la phase 5.
 *
 * Exécution : php artisan test --group=security-audit
 *
 * @group security-audit
 */
class SecurityAuditTest extends TestCase
{
    use RefreshDatabase;

    private function makeProduct(int $stock = 5): Product
    {
        return Product::create([
            'title' => 'Tajine test',
            'imageUrl' => 'https://example.test/t.jpg',
            'price' => 100,
            'salePrice' => 100,
            'totalStock' => $stock,
        ]);
    }

    private function makeOrder(User $owner, Product $product): Order
    {
        $order = Order::create([
            'user_id' => $owner->id,
            'order_status' => 'pending',
            'payment_status' => 'pending',
            'total_amount' => 100,
            'payment_id' => 'PAYPAL-ORDER-REAL',
        ]);
        $order->items()->create([
            'product_id' => $product->id,
            'title' => $product->title,
            'price' => 100,
            'quantity' => 1,
        ]);

        return $order;
    }

    public function test_anonymous_user_cannot_create_a_product(): void
    {
        $response = $this->postJson('/api/admin/products/add', [
            'title' => 'Injected',
            'price' => 1,
            'totalStock' => 1,
            'image' => 'https://example.test/x.jpg',
        ]);

        $this->assertContains($response->status(), [401, 403]);
        $this->assertDatabaseMissing('products', ['title' => 'Injected']);
    }

    public function test_regular_customer_cannot_delete_a_product(): void
    {
        $product = $this->makeProduct();
        $customer = User::factory()->create();

        $response = $this->actingAs($customer)->deleteJson("/api/admin/products/delete/{$product->id}");

        $this->assertContains($response->status(), [401, 403]);
        $this->assertDatabaseHas('products', ['id' => $product->id]);
    }

    public function test_payment_cannot_be_confirmed_without_paypal_capture(): void
    {
        $owner = User::factory()->create();
        $product = $this->makeProduct(stock: 5);
        $order = $this->makeOrder($owner, $product);

        // Aucun appel PayPal n'est simulé : un identifiant arbitraire ne doit pas suffire.
        $this->postJson('/api/order/capture', [
            'paymentId' => 'FORGED',
            'payerId' => 'FORGED-PAYER',
            'orderId' => $order->id,
        ]);

        $this->assertNotSame('paid', $order->fresh()->payment_status);
        $this->assertSame(5, $product->fresh()->totalStock);
    }

    public function test_customer_cannot_read_another_customers_orders(): void
    {
        $victim = User::factory()->create();
        $attacker = User::factory()->create();
        $this->makeOrder($victim, $this->makeProduct());

        $response = $this->actingAs($attacker)->getJson("/api/order/details/{$victim->id}");

        $this->assertNotContains($response->status(), [200]);
    }

    public function test_anonymous_user_cannot_list_all_orders(): void
    {
        $this->makeOrder(User::factory()->create(), $this->makeProduct());

        $response = $this->getJson('/api/order/details');

        $this->assertContains($response->status(), [401, 403]);
    }

    public function test_customer_cannot_read_another_customers_addresses(): void
    {
        $victim = User::factory()->create();
        $attacker = User::factory()->create();
        Address::create([
            'user_id' => $victim->id,
            'address' => '1 rue secrète',
            'city' => 'Marrakech',
            'pincode' => '40000',
            'phone' => '0600000000',
        ]);

        $response = $this->actingAs($attacker)->getJson("/api/shop/address/{$victim->id}");

        $response->assertJsonMissing(['address' => '1 rue secrète']);
    }

    public function test_3d_callback_rejects_requests_when_secret_is_not_configured(): void
    {
        config(['services.product3d.callback_secret' => null]);
        $product = $this->makeProduct();
        Product3D::create(['product_id' => $product->id, 'status' => 'processing', 'progress' => 10]);

        // Sans en-tête ET sans secret configuré, null === null ne doit pas ouvrir la route.
        $response = $this->postJson("/api/admin/products/{$product->id}/3d/callback", [
            'status' => 'failed',
        ]);

        $this->assertContains($response->status(), [401, 403]);
        $this->assertDatabaseMissing('product3ds', ['product_id' => $product->id, 'status' => 'failed']);
    }
}
