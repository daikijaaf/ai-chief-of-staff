import math, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from neural import (HONEST_LIMITS, MLP, BeliefGNN, BeliefGraph,
                    EmbeddingTable, Example, HashingEmbedder,
                    HoldoutVault, LogisticRegression, NeuralVessel,
                    auc, cosine, ece, frozen_split,
                    generate_backtest_rows, generate_synthetic,
                    log_loss, metrics, p_loss, run_experiment,
                    run_graph_experiment, train_embedding_classifier,
                    train_model)


class HashingEmbedderTest(unittest.TestCase):
    def test_deterministic_unit_norm(self):
        e = HashingEmbedder(dim=32)
        a, b = e.embed("revenue grew"), e.embed("revenue grew")
        self.assertEqual(a, b)
        self.assertAlmostEqual(math.sqrt(sum(v * v for v in a)), 1.0)

    def test_overlap_beats_disjoint(self):
        e = HashingEmbedder(dim=64)
        self.assertGreater(
            e.similarity("revenue grew after price change",
                         "revenue grew after launch"),
            e.similarity("revenue grew after price change",
                         "quantum lattice phonon scattering"))

    def test_object_source_changes_vector(self):
        e = HashingEmbedder(dim=32)
        owner = e.embed_object({"text": "fact", "source": "owner"})
        auto = e.embed_object({"text": "fact", "source": "auto"})
        self.assertNotEqual(owner, auto)
        self.assertGreater(cosine(owner, auto), 0.0)  # shared text remains

    def test_empty_text_is_zero_vector_not_crash(self):
        self.assertEqual(HashingEmbedder(dim=8).embed(""), [0.0] * 8)


class EmbeddingTableTest(unittest.TestCase):
    def test_unknown_id_deterministic_init(self):
        a, b = EmbeddingTable(dim=8, seed=1), EmbeddingTable(dim=8, seed=1)
        self.assertEqual(a.get("t1"), b.get("t1"))

    def test_update_moves_vector_against_gradient(self):
        t = EmbeddingTable(dim=4, seed=0)
        t.set("x", [0.0, 0.0, 0.0, 0.0])
        t.update("x", [1.0, -1.0, 0.0, 0.0], lr=0.1)
        self.assertEqual(t.get("x"), [-0.1, 0.1, 0.0, 0.0])

    def test_roundtrip_and_dim_guard(self):
        t = EmbeddingTable(dim=4, seed=2)
        t.get("a")
        self.assertEqual(EmbeddingTable.from_dict(t.to_dict()).get("a"),
                         t.get("a"))
        with self.assertRaises(ValueError):
            t.set("bad", [1.0, 2.0])

    def test_trained_table_separates_signal_words(self):
        texts = ["verified measured report"] * 20 + \
                ["rumor guess report"] * 20
        labels = [1.0] * 20 + [0.0] * 20
        table, head, history = train_embedding_classifier(
            texts, labels, epochs=40)
        self.assertLess(history[-1], 0.1 * history[0])
        near = dict(table.nearest("verified", k=3))
        self.assertGreater(near["measured"], 0.5)
        self.assertLess(near["rumor"], 0.0)


class MLPTest(unittest.TestCase):
    def test_gradient_matches_finite_difference(self):
        m = MLP(5, hidden_dim=4, seed=3, l2=0.01)
        x, y = [0.3, -0.7, 1.2, 0.0, 0.9], 1.0

        def loss():
            reg = 0.5 * m.l2 * (sum(w * w for row in m.W1 for w in row)
                                 + sum(w * w for w in m.W2))
            return p_loss(m.predict(x), y) + reg

        g = m.gradients(x, y)
        eps = 1e-6
        for (i, j) in [(0, 0), (2, 4), (3, 1)]:
            orig = m.W1[i][j]
            m.W1[i][j] = orig + eps
            plus = loss()
            m.W1[i][j] = orig - eps
            minus = loss()
            m.W1[i][j] = orig
            self.assertAlmostEqual(g["W1"][i][j], (plus - minus) / (2 * eps),
                                   places=5)
        orig = m.W2[1]
        m.W2[1] = orig + eps
        plus = loss()
        m.W2[1] = orig - eps
        minus = loss()
        m.W2[1] = orig
        self.assertAlmostEqual(g["W2"][1], (plus - minus) / (2 * eps),
                               places=5)

    def test_learns_xor_that_logistic_cannot(self):
        data = []
        for i in range(400):
            a, b = (i % 2), ((i // 2) % 2)
            data.append(Example(id=str(i), x=[float(a), float(b)],
                                y=float(a ^ b)))
        mlp = MLP(2, hidden_dim=8, seed=1)
        log = LogisticRegression(2, seed=1)
        train_model(mlp, data, epochs=60, lr=0.05)
        train_model(log, data, epochs=60, lr=0.05)
        self.assertGreater(metrics([mlp.predict(e.x) for e in data],
                                   [e.y for e in data])["accuracy"], 0.95)
        self.assertLess(metrics([log.predict(e.x) for e in data],
                                [e.y for e in data])["accuracy"], 0.75)

    def test_roundtrip_preserves_predictions(self):
        m = MLP(6, hidden_dim=5, seed=4)
        x = [0.1] * 6
        self.assertAlmostEqual(MLP.from_dict(m.to_dict()).predict(x),
                               m.predict(x))
        self.assertEqual(m.n_params, 5 * 6 + 5 + 5 + 1)


class BeliefGNNTest(unittest.TestCase):
    def graph(self):
        g = BeliefGraph()
        g.add_node("a", [1.0, 0.0])
        g.add_node("b", [0.9, 0.1])
        g.add_node("c", [-1.0, 0.0])
        g.add_edge("a", "b", kind="support")
        g.add_edge("a", "c", kind="refute")
        return g

    def test_refute_flips_message_sign(self):
        gnn = BeliefGNN(input_dim=2)
        agg = gnn.aggregate(self.graph())
        # a hears +b and -c: both point the same way after the flip
        self.assertGreater(agg["a"][0], 0.9)
        self.assertAlmostEqual(agg["c"][0], -1.0)  # -a

    def test_propagation_pulls_supporters_together(self):
        g = BeliefGraph()
        g.add_node("a", [1.0, 0.0])
        g.add_node("b", [0.0, 1.0])
        g.add_edge("a", "b", kind="support")
        gnn = BeliefGNN(input_dim=2)
        before = cosine(g.features["a"], g.features["b"])
        after = gnn.propagate_embeddings(g, steps=3)
        self.assertGreater(cosine(after["a"], after["b"]), before)
        self.assertEqual(g.features["a"], [1.0, 0.0])  # not mutated

    def test_training_reduces_loss(self):
        from neural import generate_belief_graph
        graph, labels = generate_belief_graph(n_nodes=120, seed=5)
        gnn = BeliefGNN(input_dim=12, seed=5)
        losses = [gnn.train_epoch(graph, labels, lr=0.08)
                  for _ in range(60)]
        self.assertLess(losses[-1], 0.5 * losses[0])

    def test_graph_experiment_beats_feature_only(self):
        r = run_graph_experiment()
        self.assertTrue(r["transductive"])
        self.assertLess(r["holdout"]["gnn"]["log_loss"],
                        r["holdout"]["feature_only_mlp"]["log_loss"])
        self.assertGreater(r["holdout"]["gnn"]["auc"], 0.9)


class DataAndHoldoutTest(unittest.TestCase):
    def test_synthetic_shape_and_labels(self):
        ex = generate_synthetic(n=50, seed=1, dim=16)
        self.assertEqual(len(ex), 50)
        self.assertEqual(len(ex[0].x), 8 + 16)
        self.assertTrue(all(e.y in (0.0, 1.0) for e in ex))
        self.assertTrue(all(e.meta["synthetic"] for e in ex))

    def test_time_split_never_trains_on_future(self):
        ex = generate_backtest_rows(n=200, seed=2)
        train, holdout, split = frozen_split(ex, by_time=True)
        self.assertLess(max(e.ts for e in train),
                        min(e.ts for e in holdout))
        self.assertFalse(set(split.train_ids) & set(split.holdout_ids))

    def test_fingerprint_detects_tampered_holdout(self):
        ex = generate_synthetic(n=100, seed=1)
        train, holdout, split = frozen_split(ex, seed=1)
        holdout[0].y = 1.0 - holdout[0].y
        with self.assertRaises(AssertionError):
            split.check(ex)

    def test_vault_is_one_shot(self):
        ex = generate_synthetic(n=100, seed=1)
        train, holdout, split = frozen_split(ex, seed=1)
        vault = HoldoutVault(holdout, split)
        vault.evaluate(lambda e: 0.5)
        with self.assertRaises(RuntimeError):
            vault.evaluate(lambda e: 0.5)
        vault.evaluate(lambda e: 0.5, force=True)
        self.assertTrue(vault.contaminated)


class MetricsTest(unittest.TestCase):
    def test_known_values(self):
        self.assertAlmostEqual(log_loss([0.5, 0.5], [1, 0]), math.log(2))
        self.assertAlmostEqual(auc([0.9, 0.1], [1, 0]), 1.0)
        self.assertAlmostEqual(auc([0.1, 0.9], [1, 0]), 0.0)
        self.assertAlmostEqual(ece([0.5, 0.5], [1, 0]), 0.0)
        self.assertGreater(ece([0.99, 0.99], [1, 0]), 0.4)


class ExperimentTest(unittest.TestCase):
    def test_mlp_beats_baselines_on_frozen_holdout(self):
        r = run_experiment(n=800, epochs=30)
        h = r["holdout"]
        self.assertEqual(r["holdout_evaluations"], 1)
        self.assertLess(h["mlp"]["log_loss"], h["logistic"]["log_loss"])
        self.assertLess(h["mlp"]["log_loss"], h["base_rate"]["log_loss"])
        self.assertLess(h["mlp"]["log_loss"],
                        h["asserted_confidence"]["log_loss"])
        self.assertIn("beats logistic", r["verdict"])
        self.assertLess(r["train_log_loss"]["mlp_last"],
                        r["train_log_loss"]["mlp_first"])

    def test_backtest_style_time_split_experiment(self):
        r = run_experiment(n=1000, epochs=30, backtest_style=True)
        self.assertIn("time split", r["kind"])
        self.assertLess(r["holdout"]["mlp"]["log_loss"],
                        r["holdout"]["asserted_confidence"]["log_loss"])


class VesselTest(unittest.TestCase):
    def test_untrained_predict_labels_its_basis(self):
        v = NeuralVessel(dim=16)
        v.add_thought("t1", "verified revenue", source="owner",
                      asserted_confidence=0.8)
        v.add_thought("t2", "rumor revenue", source="web",
                      asserted_confidence=0.8)
        p1, p2 = v.predict("t1"), v.predict("t2")
        self.assertEqual(p1["basis"], "untrained-prior-blend")
        self.assertGreater(p1["probability"], p2["probability"])

    def test_similarity_and_propagation(self):
        v = NeuralVessel(dim=32)
        v.add_thought("a", "revenue grew after price change")
        v.add_thought("b", "revenue grew after launch")
        v.add_thought("c", "quantum lattice scattering")
        self.assertEqual(v.similar("a", k=1)[0][0], "b")
        v.link("b", "a", kind="support")
        self.assertEqual(len(v.embedding("a", propagated=True)), 32)

    def test_trained_vessel_reports_trained_basis(self):
        v = NeuralVessel(dim=16)
        v.add_thought("t1", "verified measured growth", source="owner",
                      asserted_confidence=0.9, corroborations=3)
        report = v.train_on_synthetic(n=400, epochs=10)
        self.assertNotIn("model", report)
        self.assertEqual(v.predict("t1")["basis"], "trained-mlp")
        self.assertTrue(0.0 < v.predict("t1")["probability"] < 1.0)

    def test_honest_limits_stated(self):
        joined = " ".join(HONEST_LIMITS)
        self.assertIn("not a foundation model", joined)
        self.assertIn("synthetic ceiling", joined)


if __name__ == "__main__":
    unittest.main()
