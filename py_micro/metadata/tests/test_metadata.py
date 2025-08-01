"""
元数据模块测试

对应go-micro的metadata_test.go
"""

import unittest
from py_micro.metadata import (
    Metadata,
    copy_metadata,
    from_context,
    new_context,
    merge_context,
    get,
    set,
    delete,
)


class TestMetadata(unittest.TestCase):
    """测试元数据模块"""
    
    def test_metadata_set(self):
        """测试元数据设置，对应TestMetadataSet"""
        # 设置元数据
        set("Key", "val")
        
        # 获取元数据
        val = get("Key")
        self.assertIsNotNone(val, "key 'Key' not found")
        self.assertEqual(val, "val", f"key 'Key' with value 'val' != {val}")
    
    def test_metadata_delete(self):
        """测试元数据删除，对应TestMetadataDelete"""
        # 创建元数据
        md = Metadata({
            "Foo": "bar",
            "Baz": "empty"
        })
        
        # 创建上下文并删除元数据
        new_context(md)
        delete("Baz")
        
        # 检查元数据是否删除
        emd, ok = from_context()
        self.assertTrue(ok, "元数据不存在")
        
        with self.assertRaises(KeyError):
            _ = emd["Baz"]
        self.assertFalse("Baz" in emd, "key 'Baz' not deleted")
    
    def test_metadata_copy(self):
        """测试元数据复制，对应TestMetadataCopy"""
        # 创建原始元数据
        md = Metadata({
            "Foo": "bar",
            "bar": "baz"
        })
        
        # 复制元数据
        cp = copy_metadata(md)
        
        # 检查复制是否成功
        for k, v in md.items():
            self.assertIn(k, cp, f"key '{k}' not in copied metadata")
            self.assertEqual(cp[k], v, f"Got {k}:{cp[k]} for {k}:{v}")
    
    def test_metadata_context(self):
        """测试元数据上下文，对应TestMetadataContext"""
        # 创建元数据
        md = Metadata({
            "Foo": "bar"
        })
        
        # 创建上下文
        new_context(md)
        
        # 从上下文获取元数据
        emd, ok = from_context()
        self.assertTrue(ok, "Unexpected error retrieving metadata")
        self.assertEqual(emd["Foo"], md["Foo"], 
                         f"Expected key: 'Foo' val: {md['Foo']}, got key: 'Foo' val: {emd['Foo']}")
        self.assertEqual(len(emd), 1, f"Expected metadata length 1 got {len(emd)}")
    
    def test_merge_context(self):
        """测试合并元数据上下文，对应TestMergeContext"""
        # 测试用例1：匹配键，overwrite=False
        md1 = Metadata({"Foo": "bar", "Sumo": "demo"})
        new_context(md1)
        merge_context(Metadata({"Sumo": "demo2"}), overwrite=False)
        emd1, _ = from_context()
        self.assertEqual(emd1["Sumo"], "demo", "Overwrite occurred when it shouldn't")
        self.assertEqual(emd1["Foo"], "bar", "Existing key was modified")
        
        # 测试用例2：匹配键，overwrite=True
        md2 = Metadata({"Foo": "bar", "Sumo": "demo"})
        new_context(md2)
        merge_context(Metadata({"Sumo": "demo2"}), overwrite=True)
        emd2, _ = from_context()
        self.assertEqual(emd2["Sumo"], "demo2", "Overwrite didn't occur when it should")
        self.assertEqual(emd2["Foo"], "bar", "Unrelated key was modified")


if __name__ == "__main__":
    unittest.main()